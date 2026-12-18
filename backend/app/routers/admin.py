"""Administrator endpoints (JWT required, except login)."""
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from sqlalchemy import case, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import db as dbmod
from ..db import get_db
from ..ingest.extract import ExtractionError
from ..ingest.service import index_source
from ..intents import INTENTS
from ..limiter import limiter
from ..models import Admin, Enquiry, Feedback, Message, Passage, Source, now
from ..schemas import (EnquiryOut, EnquiryUpdate, FeedbackOut, FeedbackUpdate, LoginRequest, SourceIn, SourceOut,
                       SourceUpdate, TokenResponse)
from ..security import create_token, current_admin, verify_password
from ..services import email
from ..state import AppState, get_state

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin", tags=["admin"])
auth = [Depends(current_admin)]


# ---------------------------------------------------------------- UC-07 log in
@router.post("/auth/login", response_model=TokenResponse)
@limiter.limit("10/minute")
def login(request: Request, body: LoginRequest, db: Session = Depends(get_db)):
    admin = db.scalar(select(Admin).where(func.lower(Admin.email) == str(body.email).lower()))
    if admin is None or not verify_password(body.password, admin.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    token, expires = create_token(admin)
    return TokenResponse(access_token=token, expires_in=expires, name=admin.full_name, role=admin.role)


@router.get("/me", dependencies=auth)
def me(admin: Admin = Depends(current_admin)):
    return {"name": admin.full_name, "email": admin.email, "role": admin.role}


# ---------------------------------------------------------------- UC-08 / UC-09 sources
def _source_out(db: Session, sources: list[Source]) -> list[SourceOut]:
    counts = dict(db.execute(select(Passage.source_id, func.count()).group_by(Passage.source_id)).all())
    return [SourceOut.model_validate(s).model_copy(update={"passage_count": counts.get(s.source_id, 0)})
            for s in sources]


def run_index_job(state: AppState, source_ids: list[uuid.UUID]) -> None:
    """Background job: index the given sources, then rebuild the in-memory retrieval index."""
    with dbmod.SessionLocal() as db:
        for sid in source_ids:
            src = db.get(Source, sid)
            if src is None:
                continue
            try:
                index_source(db, src, state.embedder, state.settings.chunk_words,
                             state.settings.chunk_overlap_words)
            except ExtractionError:
                pass  # status already set to "failed"
        state.retriever.rebuild(db)


@router.get("/sources", response_model=list[SourceOut], dependencies=auth)
def list_sources(db: Session = Depends(get_db)):
    return _source_out(db, list(db.scalars(select(Source).order_by(Source.category, Source.title))))


@router.post("/sources", response_model=SourceOut, status_code=201)
def add_source(body: SourceIn, background: BackgroundTasks, state: AppState = Depends(get_state),
               admin: Admin = Depends(current_admin), db: Session = Depends(get_db)):
    src = Source(title=body.title, url=str(body.url), doc_type=body.doc_type, category=body.category,
                 status="indexing", added_by=admin.admin_id)
    db.add(src)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A source with this URL already exists")
    background.add_task(run_index_job, state, [src.source_id])
    return _source_out(db, [src])[0]


@router.patch("/sources/{source_id}", response_model=SourceOut, dependencies=auth)
def edit_source(source_id: uuid.UUID, body: SourceUpdate, state: AppState = Depends(get_state),
                db: Session = Depends(get_db)):
    src = db.get(Source, source_id) or _not_found("Source")
    changed_retrieval = False
    if body.title is not None:
        src.title = body.title
        changed_retrieval = True
    if body.category is not None and body.category != src.category:
        src.category = body.category
        db.execute(update(Passage).where(Passage.source_id == src.source_id).values(category=body.category))
        changed_retrieval = True
    if body.status is not None and body.status != src.status:
        if body.status == "active" and not src.passages:
            raise HTTPException(400, "This source has no passages yet; re-index it instead")
        src.status = body.status
        changed_retrieval = True
    db.commit()
    if changed_retrieval:
        state.retriever.rebuild(db)  # disabled passages leave retrieval immediately (UC-08 2a)
    return _source_out(db, [src])[0]


@router.post("/sources/{source_id}/reindex", response_model=SourceOut, dependencies=auth)
def reindex_source(source_id: uuid.UUID, background: BackgroundTasks, state: AppState = Depends(get_state),
                   db: Session = Depends(get_db)):
    src = db.get(Source, source_id) or _not_found("Source")
    src.status = "indexing"
    db.commit()
    background.add_task(run_index_job, state, [src.source_id])
    return _source_out(db, [src])[0]


@router.post("/reindex", dependencies=auth)
def reindex_all(background: BackgroundTasks, state: AppState = Depends(get_state), db: Session = Depends(get_db)):
    ids = list(db.scalars(select(Source.source_id).where(Source.status != "disabled")))
    db.execute(update(Source).where(Source.source_id.in_(ids)).values(status="indexing"))
    db.commit()
    background.add_task(run_index_job, state, ids)
    return {"queued": len(ids)}


# ---------------------------------------------------------------- UC-10 enquiries
@router.get("/enquiries", response_model=list[EnquiryOut], dependencies=auth)
def list_enquiries(status: Literal["open", "answered", "closed"] | None = None, db: Session = Depends(get_db)):
    q = select(Enquiry).order_by(Enquiry.created_at.desc())
    if status:
        q = q.where(Enquiry.status == status)
    return list(db.scalars(q.limit(500)))


@router.patch("/enquiries/{enquiry_id}", response_model=EnquiryOut)
def update_enquiry(enquiry_id: uuid.UUID, body: EnquiryUpdate, background: BackgroundTasks,
                   admin: Admin = Depends(current_admin), db: Session = Depends(get_db)):
    enq = db.get(Enquiry, enquiry_id) or _not_found("Enquiry")
    if body.reply:
        enq.reply, enq.replied_by, enq.replied_at = body.reply, admin.admin_id, now()
        enq.status = body.status or "answered"
        background.add_task(email.enquiry_reply, enq.name, enq.email, enq.question, body.reply)
    elif body.status:
        enq.status = body.status
    else:
        raise HTTPException(400, "Send a reply or a new status")
    db.commit()
    return enq


# ---------------------------------------------------------------- UC-11 feedback and analytics
@router.get("/feedback", response_model=list[FeedbackOut], dependencies=auth)
def list_feedback(rating: int | None = Query(default=None, ge=-1, le=1), reviewed: bool | None = None,
                  db: Session = Depends(get_db)):
    q = select(Feedback, Message).join(Message, Message.message_id == Feedback.message_id) \
        .order_by(Feedback.created_at.desc())
    if rating is not None:
        q = q.where(Feedback.rating == rating)
    if reviewed is not None:
        q = q.where(Feedback.reviewed == reviewed)
    out = []
    for fb, msg in db.execute(q.limit(500)).all():
        question = db.scalar(select(Message.content).where(
            Message.session_id == msg.session_id, Message.role == "user",
            Message.created_at <= msg.created_at).order_by(Message.created_at.desc()).limit(1))
        out.append(FeedbackOut(feedback_id=fb.feedback_id, message_id=fb.message_id, rating=fb.rating,
                               comment=fb.comment, reviewed=fb.reviewed, created_at=fb.created_at,
                               question=question, answer=msg.content, abstained=msg.abstained))
    return out


@router.patch("/feedback/{feedback_id}", status_code=204, dependencies=auth)
def review_feedback(feedback_id: uuid.UUID, body: FeedbackUpdate, db: Session = Depends(get_db)):
    fb = db.get(Feedback, feedback_id) or _not_found("Feedback")
    fb.reviewed = body.reviewed
    db.commit()


@router.get("/analytics/summary", dependencies=auth)
def analytics(days: int = 30, state: AppState = Depends(get_state), db: Session = Depends(get_db)):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    users = select(Message).where(Message.role == "user", Message.created_at >= since).subquery()
    bots = select(Message).where(Message.role == "assistant", Message.created_at >= since).subquery()

    total_q = db.scalar(select(func.count()).select_from(users)) or 0
    answers, abstained, avg_latency = db.execute(select(
        func.count(), func.sum(case((bots.c.abstained, 1), else_=0)), func.avg(bots.c.latency_ms))).one()
    by_day = db.execute(select(func.date(users.c.created_at).label("d"), func.count())
                        .group_by("d").order_by("d")).all()
    top_intents = db.execute(select(users.c.intent, func.count().label("n")).group_by(users.c.intent)
                             .order_by(func.count().desc()).limit(14)).all()
    ratings = dict(db.execute(select(Feedback.rating, func.count()).where(Feedback.created_at >= since)
                              .group_by(Feedback.rating)).all())

    # Recent questions the assistant could not answer
    unanswered = []
    for m in db.scalars(select(Message).where(Message.role == "assistant", Message.abstained.is_(True),
                                              Message.created_at >= since)
                        .order_by(Message.created_at.desc()).limit(20)):
        q = db.execute(select(Message.content, Message.intent).where(
            Message.session_id == m.session_id, Message.role == "user", Message.created_at <= m.created_at)
            .order_by(Message.created_at.desc()).limit(1)).first()
        if q:
            unanswered.append({"question": q.content, "intent": q.intent, "at": m.created_at})

    open_enquiries = db.scalar(select(func.count()).where(Enquiry.status == "open")) or 0
    sources = dict(db.execute(select(Source.status, func.count()).group_by(Source.status)).all())
    return {
        "days": days,
        "questions": total_q,
        "answers": answers or 0,
        "abstention_rate": round((abstained or 0) / answers, 3) if answers else 0.0,
        "avg_latency_ms": int(avg_latency) if avg_latency else None,
        "questions_by_day": [{"date": str(d), "count": n} for d, n in by_day],
        "top_intents": [{"intent": i, "label": INTENTS.get(i or "", i or "unknown"), "count": n}
                        for i, n in top_intents],
        "ratings": {"helpful": ratings.get(1, 0), "not_helpful": ratings.get(-1, 0)},
        "unanswered": unanswered,
        "open_enquiries": open_enquiries,
        "sources": sources,
        "passages_indexed": state.retriever.size,
    }


def _not_found(what: str):
    raise HTTPException(404, f"{what} not found")
