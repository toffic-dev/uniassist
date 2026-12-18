"""Data retention (Design Document, Section 8): chat logs 90 days, enquiries one academic year."""
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import ChatSession, Enquiry

log = logging.getLogger(__name__)


def purge_old_data(db: Session, chat_days: int, enquiry_days: int) -> tuple[int, int]:
    nowt = datetime.now(timezone.utc)
    old_sessions = list(db.scalars(select(ChatSession).where(
        ChatSession.last_active < nowt - timedelta(days=chat_days))))
    for s in old_sessions:  # ORM delete so messages, citations and feedback cascade on every database
        db.delete(s)
    n_enq = db.execute(delete(Enquiry).where(Enquiry.created_at < nowt - timedelta(days=enquiry_days))).rowcount
    db.commit()
    if old_sessions or n_enq:
        log.info("Retention: deleted %d chat sessions and %d enquiries", len(old_sessions), n_enq)
    return len(old_sessions), n_enq
