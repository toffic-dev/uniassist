"""Public endpoints used by the chat application."""
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..limiter import limiter
from ..models import ChatSession, Enquiry, Feedback, Message
from ..schemas import (ChatRequest, ChatResponse, EnquiryRequest, FeedbackRequest, MessageOut, SourceRef)
from ..services import email
from ..state import AppState, get_state

router = APIRouter(prefix="/api", tags=["public"])


@router.get("/health")
def health(state: AppState = Depends(get_state), db: Session = Depends(get_db)):
    db.execute(select(1))
    return {"status": "ok", "passages_indexed": state.retriever.size,
            "intent_model": state.classifier.ready, "llm": state.llm.name}


@router.post("/chat", response_model=ChatResponse)
@limiter.limit(get_settings().chat_rate_limit)
def chat(request: Request, body: ChatRequest, state: AppState = Depends(get_state),
         db: Session = Depends(get_db)):
    sess, r = state.pipeline.answer(db, body.session_id, body.message, body.user_type)
    return ChatResponse(session_id=sess.session_id, message_id=r.message_id, status=r.status, answer=r.answer,
                        sources=r.sources, intent=r.intent, confidence=r.confidence, referral=r.referral,
                        suggestions=r.suggestions, standalone_question=r.standalone_question)


@router.get("/sessions/{session_id}/messages", response_model=list[MessageOut])
def session_messages(session_id: uuid.UUID, db: Session = Depends(get_db)):
    sess = db.get(ChatSession, session_id)
    if sess is None:
        return []
    out = []
    for m in sess.messages:
        sources, seen = [], set()
        for c in m.citations:
            src = c.passage.source
            if src.url not in seen:
                seen.add(src.url)
                sources.append(SourceRef(title=src.title, url=src.url, section=c.passage.section))
        out.append(MessageOut(message_id=m.message_id, role=m.role, content=m.content, abstained=m.abstained,
                              created_at=m.created_at, sources=sources,
                              rating=m.feedback.rating if m.feedback else None))
    return out


@router.delete("/sessions/{session_id}", status_code=204)
def clear_session(session_id: uuid.UUID, db: Session = Depends(get_db)):
    sess = db.get(ChatSession, session_id)
    if sess is not None:
        db.delete(sess)
        db.commit()


@router.post("/messages/{message_id}/feedback", status_code=204)
def rate_message(message_id: uuid.UUID, body: FeedbackRequest, db: Session = Depends(get_db)):
    msg = db.get(Message, message_id)
    if msg is None or msg.role != "assistant" or msg.session_id != body.session_id:
        raise HTTPException(404, "Message not found")
    fb = db.scalar(select(Feedback).where(Feedback.message_id == message_id))
    if fb is None:
        db.add(Feedback(message_id=message_id, rating=body.rating, comment=body.comment))
    else:  # the user changed their rating
        fb.rating, fb.comment, fb.reviewed = body.rating, body.comment, False
    db.commit()


@router.post("/enquiries", status_code=201)
@limiter.limit("5/hour")
def submit_enquiry(request: Request, body: EnquiryRequest, background: BackgroundTasks,
                   db: Session = Depends(get_db)):
    session_id = body.session_id
    if session_id and db.scalar(select(func.count()).where(ChatSession.session_id == session_id)) == 0:
        session_id = None
    enq = Enquiry(session_id=session_id, name=body.name, email=str(body.email), question=body.question)
    db.add(enq)
    db.commit()
    background.add_task(email.enquiry_received, enq.name, enq.email, enq.question)
    return {"enquiry_id": str(enq.enquiry_id), "status": enq.status}
