"""Question-answering pipeline (Design Document, Figures 5 and 6, Table 6).

Steps: load history -> rewrite follow-ups -> classify intent -> greeting / out-of-scope checks ->
hybrid retrieval -> evidence gate -> LLM answer -> model abstention and citation checks -> save.
"""
import logging
import re
import time
import uuid
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..intents import referral_for
from ..models import ChatSession, Message, MessageCitation, now
from ..places import Gazetteer
from .classifier import Prediction
from .llm import LLMError, short_id

log = logging.getLogger(__name__)

HISTORY_MESSAGES = 6
_FOLLOW_UP = re.compile(r"\b(it|its|that|this|those|these|they|them|their|there|he|she|same|also|what about|"
                        r"how about|and for|then)\b", re.I)

GREETING_REPLY = ("Hello! I'm UniAssist. I can answer questions about KNUST admissions and student support "
                  "using official KNUST sources. What would you like to know?")
SUGGESTIONS = [
    "What are the entry requirements for Computer Science?",
    "How do I apply for undergraduate admission?",
    "How much are the fees for first-year students?",
    "How do I get accommodation on campus?",
]
REFERRAL_TEXT = ("I couldn't find a reliable answer to that in the official KNUST sources I have, so I don't "
                 "want to guess. You can contact {office} directly, or send your question to KNUST staff "
                 "using the enquiry form and they will reply by email.")
OUT_OF_SCOPE_TEXT = ("I can only help with KNUST admissions and student support services, such as entry "
                     "requirements, applications, fees, registration, accommodation and ICT services. For other "
                     "questions, please contact {office}, or use the enquiry form.")
ERROR_TEXT = "Sorry, I'm having trouble answering right now. Please try again in a few minutes."


@dataclass
class ChatResult:
    message_id: uuid.UUID
    status: str                      # "answered", "referred", "greeting" or "error"
    answer: str
    intent: str | None
    confidence: float | None
    sources: list[dict] = field(default_factory=list)
    referral: dict | None = None
    suggestions: list[str] = field(default_factory=list)
    standalone_question: str | None = None


class Pipeline:
    def __init__(self, classifier, retriever, llm, settings, gazetteer: Gazetteer | None = None):
        self.gazetteer = gazetteer or Gazetteer()
        self.classifier = classifier
        self.retriever = retriever
        self.llm = llm
        self.s = settings

    # ---------------------------------------------------------------- helpers
    @staticmethod
    def get_or_create_session(db: Session, session_id: uuid.UUID | None, user_type: str | None) -> ChatSession:
        sess = db.get(ChatSession, session_id) if session_id else None
        if sess is None:
            sess = ChatSession(session_id=session_id or uuid.uuid4(), user_type=user_type)
            db.add(sess)
            db.flush()
        elif user_type and not sess.user_type:
            sess.user_type = user_type
        return sess

    @staticmethod
    def load_history(db: Session, session_id: uuid.UUID) -> list[tuple[str, str]]:
        rows = db.execute(select(Message.role, Message.content).where(Message.session_id == session_id)
                          .order_by(Message.created_at.desc()).limit(HISTORY_MESSAGES)).all()
        return [(r.role, r.content) for r in reversed(rows)]

    @staticmethod
    def is_follow_up(question: str, history) -> bool:
        if not any(r == "user" for r, _ in history):
            return False
        return len(question.split()) <= 5 or bool(_FOLLOW_UP.search(question))

    # ---------------------------------------------------------------- main
    def answer(self, db: Session, session_id: uuid.UUID | None, question: str,
               user_type: str | None = None) -> tuple[ChatSession, ChatResult]:
        started = time.perf_counter()
        question = question.strip()
        sess = self.get_or_create_session(db, session_id, user_type)
        history = self.load_history(db, sess.session_id)

        standalone = question
        if history and self.is_follow_up(question, history):
            standalone = self.llm.rewrite(question, history)

        # Location questions ("where is Conti?") are answered from the campus places list
        place = self.gazetteer.location_query(standalone)
        # Nicknames get their official name added, so retrieval can match official pages
        standalone = self.gazetteer.expand(standalone)

        # Classify the original message for greetings, the standalone question for the topic
        first = self.classifier.predict(question)
        if place is not None:
            pred = Prediction("contacts_locations", 1.0)
        else:
            pred = first if first.intent == "greetings" else self.classifier.predict(standalone)
        user_msg = Message(session_id=sess.session_id, role="user", content=question,
                           intent=pred.intent, intent_confidence=pred.confidence, created_at=now())
        db.add(user_msg)

        def finish(status, text, abstained, citations=(), sources=(), referral=None, suggestions=()):
            msg = Message(session_id=sess.session_id, role="assistant", content=text, abstained=abstained,
                          latency_ms=int((time.perf_counter() - started) * 1000), created_at=now())
            db.add(msg)
            db.flush()
            for rank, (pid, score) in enumerate(citations, start=1):
                db.add(MessageCitation(message_id=msg.message_id, passage_id=pid, rank=rank, score=score))
            sess.last_active = now()
            db.commit()
            return sess, ChatResult(msg.message_id, status, text, pred.intent, round(pred.confidence, 3),
                                    list(sources), referral, list(suggestions),
                                    standalone if standalone != question else None)

        def refer(template=REFERRAL_TEXT):
            ref = dict(referral_for(pred.intent), enquiry_form=True)
            return finish("referred", template.format(office=ref["office"]), True, referral=ref)

        if place is not None:
            return finish("answered", self.gazetteer.answer(place), False, sources=self.gazetteer.sources(place))

        th = self.s.intent_threshold
        if pred.intent == "greetings" and pred.confidence >= th:
            return finish("greeting", GREETING_REPLY, False, suggestions=SUGGESTIONS)
        if pred.intent == "out_of_scope" and pred.confidence >= th:
            return refer(OUT_OF_SCOPE_TEXT)

        result = self.retriever.search(db, standalone, pred.intent)
        log.info("retrieval: best_sim=%.3f overlap=%s n=%d", result.best_similarity, result.overlap_in_top_k,
                 len(result.passages))
        if (not result.passages or result.best_similarity < self.s.similarity_threshold
                or (self.s.require_overlap and not result.overlap_in_top_k)):
            return refer()

        try:
            out = self.llm.generate(standalone, history, result.passages)
        except LLMError as e:
            log.error("LLM call failed: %s", e)
            return finish("error", ERROR_TEXT, True)

        if not out.answerable or not out.answer:
            return refer()
        by_short = {short_id(i): p for i, p in enumerate(result.passages)}
        cited = [by_short[i] for i in dict.fromkeys(out.passage_ids) if i in by_short]
        if not cited:
            return refer()

        sources, seen = [], set()
        for p in cited:
            if p.url not in seen:
                seen.add(p.url)
                sources.append({"title": p.title, "url": p.url, "section": p.section})
        return finish("answered", out.answer, False,
                      citations=[(p.passage_id, round(p.score, 5)) for p in cited], sources=sources)
