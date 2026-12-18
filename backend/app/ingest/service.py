"""Index a source: download -> extract -> chunk -> embed -> replace its passages (UC-08, UC-09)."""
import logging
import uuid

from sqlalchemy import delete
from sqlalchemy.orm import Session

from ..models import Passage, Source, now
from .chunk import chunk_blocks
from .extract import ExtractionError, extract

log = logging.getLogger(__name__)


def index_source(db: Session, source: Source, embedder, size: int = 400, overlap: int = 60,
                 blocks: list[tuple[str | None, str]] | None = None) -> int:
    """Re-build the passages of one source. Returns the number of passages created.

    On failure the source is marked "failed" and its old passages are kept out of retrieval.
    `blocks` can be passed directly (used by tests and for local files).
    """
    try:
        blocks = blocks if blocks is not None else extract(source.url, source.doc_type)
        chunks = chunk_blocks(blocks, size, overlap)
        if not chunks:
            raise ExtractionError("No passages could be created")
        vectors = embedder.embed([f"{source.title}. {c.section or ''}. {c.content}" for c in chunks])
    except Exception as e:
        log.warning("Indexing failed for %s: %s", source.url, e)
        source.status = "failed"
        db.commit()
        raise ExtractionError(str(e)) from e

    db.execute(delete(Passage).where(Passage.source_id == source.source_id))
    for c, v in zip(chunks, vectors):
        db.add(Passage(passage_id=uuid.uuid4(), source_id=source.source_id, section=(c.section or None),
                       content=c.content, category=source.category, embedding=[float(x) for x in v],
                       token_count=c.words))
    source.status = "active"
    source.retrieved_at = now()
    db.commit()
    log.info("Indexed %s: %d passages", source.url, len(chunks))
    return len(chunks)
