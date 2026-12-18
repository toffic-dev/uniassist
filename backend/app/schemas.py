"""Pydantic request and response models (Design Document, Section 7)."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl, field_validator

from .intents import TOPICAL_INTENTS

UserType = Literal["prospective", "admitted", "current"]


class _Strip(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


# ---------------------------------------------------------------- chat
class ChatRequest(_Strip):
    session_id: uuid.UUID | None = None
    message: str = Field(min_length=1, max_length=500)
    user_type: UserType | None = None


class SourceRef(BaseModel):
    title: str
    url: str
    section: str | None = None


class Referral(BaseModel):
    office: str
    email: str | None = None
    phone: str | None = None
    url: str
    enquiry_form: bool = True


class ChatResponse(BaseModel):
    session_id: uuid.UUID
    message_id: uuid.UUID
    status: Literal["answered", "referred", "greeting", "error"]
    answer: str
    sources: list[SourceRef] = []
    intent: str | None = None
    confidence: float | None = None
    referral: Referral | None = None
    suggestions: list[str] = []
    standalone_question: str | None = None


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    message_id: uuid.UUID
    role: str
    content: str
    abstained: bool
    created_at: datetime
    sources: list[SourceRef] = []
    rating: int | None = None


class FeedbackRequest(_Strip):
    session_id: uuid.UUID
    rating: Literal[1, -1]
    comment: str | None = Field(default=None, max_length=1000)


class EnquiryRequest(_Strip):
    session_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    question: str = Field(min_length=5, max_length=2000)


# ---------------------------------------------------------------- admin
class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)  # only looked up, so no strict validation
    password: str = Field(min_length=1, max_length=200)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    name: str
    role: str


class SourceIn(_Strip):
    title: str = Field(min_length=1, max_length=255)
    url: HttpUrl
    doc_type: Literal["html", "pdf"]
    category: str

    @field_validator("category")
    @classmethod
    def _cat(cls, v):
        if v not in TOPICAL_INTENTS:
            raise ValueError(f"category must be one of {TOPICAL_INTENTS}")
        return v


class SourceUpdate(_Strip):
    title: str | None = Field(default=None, max_length=255)
    category: str | None = None
    status: Literal["active", "disabled"] | None = None

    @field_validator("category")
    @classmethod
    def _cat(cls, v):
        if v is not None and v not in TOPICAL_INTENTS:
            raise ValueError(f"category must be one of {TOPICAL_INTENTS}")
        return v


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    source_id: uuid.UUID
    title: str
    url: str
    doc_type: str
    category: str
    status: str
    retrieved_at: datetime | None
    passage_count: int = 0


class EnquiryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    enquiry_id: uuid.UUID
    session_id: uuid.UUID | None
    name: str
    email: str
    question: str
    status: str
    reply: str | None
    created_at: datetime
    replied_at: datetime | None


class EnquiryUpdate(_Strip):
    reply: str | None = Field(default=None, min_length=1, max_length=5000)
    status: Literal["open", "answered", "closed"] | None = None


class FeedbackOut(BaseModel):
    feedback_id: uuid.UUID
    message_id: uuid.UUID
    rating: int
    comment: str | None
    reviewed: bool
    created_at: datetime
    question: str | None
    answer: str
    abstained: bool


class FeedbackUpdate(BaseModel):
    reviewed: bool
