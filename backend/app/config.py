"""Application settings, read from environment variables or backend/.env."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # Database: PostgreSQL + pgvector in production (Neon). SQLite works for local development and tests.
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'uniassist.db').as_posix()}"

    # Security
    jwt_secret: str = "change-me-in-production"
    jwt_expiry_minutes: int = 60
    cors_origins: str = "http://localhost:5173"
    chat_rate_limit: str = "20/minute"

    # Language model (Anthropic Claude). Without an API key the assistant falls back to an
    # extractive mode that quotes the best passage, so the system can be demonstrated offline.
    anthropic_api_key: str = ""
    llm_model: str = "claude-opus-5-5"
    rewrite_model: str = "claude-haiku-5-5"
    llm_timeout_seconds: float = 30.0

    # Embeddings and models
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384
    intent_model_path: str = str(BACKEND_DIR / "models" / "intent_classifier.joblib")

    # Confidence checks (Design Document, Table 6). Tune on the validation set in Phase 5.
    intent_threshold: float = 0.80
    similarity_threshold: float = 0.45
    top_k: int = 5
    category_boost: float = 0.2   # fused score x 1.2 for passages in the predicted category
    require_overlap: bool = True  # abstain unless a passage is in the top k of both BM25 and vector lists

    # Passage splitting
    chunk_words: int = 400
    chunk_overlap_words: int = 60

    # Email (Brevo). Without a key, emails are written to the log instead of being sent.
    brevo_api_key: str = ""
    mail_from: str = "uniassist@example.com"
    mail_from_name: str = "UniAssist"
    admin_notify_email: str = ""

    # Retention (Design Document, Section 8)
    chat_retention_days: int = 90
    enquiry_retention_days: int = 365

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
