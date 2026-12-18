"""Database tables. They follow the data dictionary in the System Design Document (Section 6.1)."""
import uuid
from datetime import datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import (JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, SmallInteger, String,
                        Text, Uuid)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .config import get_settings
from .db import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


# pgvector column on PostgreSQL; a JSON list of floats on SQLite (local development and tests).
EmbeddingType = Vector(get_settings().embedding_dim).with_variant(JSON(), "sqlite")


class Admin(Base):
    __tablename__ = "admin"
    admin_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    full_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(120), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="admin")  # "admin" or "editor"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Source(Base):
    __tablename__ = "source"
    source_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255))
    url: Mapped[str] = mapped_column(Text, unique=True)
    doc_type: Mapped[str] = mapped_column(String(10))  # "html" or "pdf"
    category: Mapped[str] = mapped_column(String(50))
    # "active", "disabled" or "failed"; "indexing" while a re-index job is running
    status: Mapped[str] = mapped_column(String(20), default="indexing")
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    added_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("admin.admin_id", ondelete="SET NULL"))
    passages: Mapped[list["Passage"]] = relationship(back_populates="source", cascade="all, delete-orphan")


class Passage(Base):
    __tablename__ = "passage"
    passage_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source.source_id", ondelete="CASCADE"), index=True)
    section: Mapped[str | None] = mapped_column(String(255))
    content: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(50))
    embedding = mapped_column(EmbeddingType, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    source: Mapped[Source] = relationship(back_populates="passages")


class ChatSession(Base):
    __tablename__ = "chat_session"
    session_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_type: Mapped[str | None] = mapped_column(String(20))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    last_active: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    messages: Mapped[list["Message"]] = relationship(back_populates="session", cascade="all, delete-orphan",
                                                     order_by="Message.created_at")


class Message(Base):
    __tablename__ = "message"
    __table_args__ = (Index("ix_message_session_created", "session_id", "created_at"),)
    message_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chat_session.session_id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(String(10))  # "user" or "assistant"
    content: Mapped[str] = mapped_column(Text)
    intent: Mapped[str | None] = mapped_column(String(50))
    intent_confidence: Mapped[float | None] = mapped_column(Float)
    abstained: Mapped[bool] = mapped_column(Boolean, default=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    session: Mapped[ChatSession] = relationship(back_populates="messages")
    citations: Mapped[list["MessageCitation"]] = relationship(cascade="all, delete-orphan",
                                                              order_by="MessageCitation.rank")
    feedback: Mapped["Feedback | None"] = relationship(cascade="all, delete-orphan", uselist=False)


class MessageCitation(Base):
    __tablename__ = "message_citation"
    message_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("message.message_id", ondelete="CASCADE"),
                                                  primary_key=True)
    passage_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("passage.passage_id", ondelete="CASCADE"),
                                                  primary_key=True)
    rank: Mapped[int] = mapped_column(SmallInteger)
    score: Mapped[float] = mapped_column(Float)
    passage: Mapped[Passage] = relationship()


class Feedback(Base):
    __tablename__ = "feedback"
    feedback_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    message_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("message.message_id", ondelete="CASCADE"),
                                                  unique=True)
    rating: Mapped[int] = mapped_column(SmallInteger)  # 1 = helpful, -1 = not helpful
    comment: Mapped[str | None] = mapped_column(Text)
    reviewed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Enquiry(Base):
    __tablename__ = "enquiry"
    __table_args__ = (Index("ix_enquiry_status_created", "status", "created_at"),)
    enquiry_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("chat_session.session_id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(120))
    question: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")  # "open", "answered", "closed"
    reply: Mapped[str | None] = mapped_column(Text)
    replied_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("admin.admin_id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class IntentExample(Base):
    __tablename__ = "intent_example"
    example_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    text: Mapped[str] = mapped_column(Text)
    intent: Mapped[str] = mapped_column(String(50))
    origin: Mapped[str] = mapped_column(String(20))  # "survey", "faq" or "paraphrase"
    split: Mapped[str] = mapped_column(String(10))  # "train", "validation" or "test"
