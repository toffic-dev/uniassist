"""Hybrid retrieval: BM25 keyword search + vector search, merged with Reciprocal Rank Fusion (RRF).

The BM25 index is held in memory and rebuilt from active passages at start-up and after each re-index
(Design Document, Section 6.2). Vector search uses pgvector on PostgreSQL and NumPy on SQLite.
"""
import logging
import threading
import uuid
from dataclasses import dataclass, field

import numpy as np
from rank_bm25 import BM25Okapi
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..models import Passage, Source
from .text import tokens

log = logging.getLogger(__name__)

RRF_K = 60          # standard RRF constant (Cormack et al., 2009)
CANDIDATES = 20     # depth of each ranked list before fusion


@dataclass
class RetrievedPassage:
    passage_id: uuid.UUID
    content: str
    section: str | None
    category: str
    title: str
    url: str
    score: float = 0.0              # fused RRF score (after category boost)
    similarity: float = 0.0         # cosine similarity to the question
    bm25_rank: int | None = None    # 1-based rank in the BM25 list
    vector_rank: int | None = None  # 1-based rank in the vector list


@dataclass
class RetrievalResult:
    passages: list[RetrievedPassage] = field(default_factory=list)
    best_similarity: float = 0.0
    overlap_in_top_k: bool = False  # some passage is in the top k of BOTH lists


@dataclass
class _Index:
    ids: list[uuid.UUID]
    meta: dict[uuid.UUID, RetrievedPassage]
    bm25: BM25Okapi | None
    matrix: np.ndarray | None  # only used when the database is not PostgreSQL


class HybridRetriever:
    def __init__(self, embedder, top_k: int = 5, category_boost: float = 0.2, use_pgvector: bool = False):
        self.embedder = embedder
        self.top_k = top_k
        self.category_boost = category_boost
        self.use_pgvector = use_pgvector
        self._index = _Index([], {}, None, None)
        self._lock = threading.Lock()

    @property
    def size(self) -> int:
        return len(self._index.ids)

    def rebuild(self, db: Session) -> int:
        """Reload active passages into memory. Returns the number of passages indexed."""
        cols = [Passage.passage_id, Passage.content, Passage.section, Passage.category, Source.title, Source.url]
        if not self.use_pgvector:
            cols.append(Passage.embedding)
        rows = db.execute(select(*cols).join(Source).where(Source.status == "active")).all()
        ids, meta, vecs = [], {}, []
        for r in rows:
            ids.append(r.passage_id)
            meta[r.passage_id] = RetrievedPassage(r.passage_id, r.content, r.section, r.category, r.title, r.url)
            if not self.use_pgvector:
                vecs.append(np.asarray(r.embedding, dtype=np.float32))
        bm25 = BM25Okapi([tokens(meta[i].content + " " + (meta[i].section or "") + " " + meta[i].title)
                          for i in ids]) if ids else None
        matrix = np.vstack(vecs) if vecs else None
        with self._lock:
            self._index = _Index(ids, meta, bm25, matrix)
        log.info("Retrieval index rebuilt with %d passages", len(ids))
        return len(ids)

    # ------------------------------------------------------------------ search
    def _bm25_ranking(self, idx: _Index, query: str) -> list[uuid.UUID]:
        q = tokens(query)
        if not q or idx.bm25 is None:
            return []
        scores = idx.bm25.get_scores(q)
        order = np.argsort(-scores)[:CANDIDATES]
        return [idx.ids[i] for i in order if scores[i] > 0]

    def _vector_ranking(self, db: Session, idx: _Index, qvec: np.ndarray) -> list[tuple[uuid.UUID, float]]:
        if not idx.ids:
            return []
        if self.use_pgvector:
            vec = "[" + ",".join(f"{x:.6f}" for x in qvec) + "]"
            rows = db.execute(text(
                "SELECT p.passage_id, 1 - (p.embedding <=> CAST(:q AS vector)) AS sim "
                "FROM passage p JOIN source s ON s.source_id = p.source_id "
                "WHERE s.status = 'active' ORDER BY p.embedding <=> CAST(:q AS vector) LIMIT :n"),
                {"q": vec, "n": CANDIDATES}).all()
            return [(uuid.UUID(str(r[0])), float(r[1])) for r in rows if uuid.UUID(str(r[0])) in idx.meta]
        sims = idx.matrix @ qvec
        order = np.argsort(-sims)[:CANDIDATES]
        return [(idx.ids[i], float(sims[i])) for i in order]

    def search(self, db: Session, query: str, intent: str | None = None) -> RetrievalResult:
        idx = self._index
        if not idx.ids:
            return RetrievalResult()
        qvec = self.embedder.embed_one(query)
        bm25 = self._bm25_ranking(idx, query)
        vector = self._vector_ranking(db, idx, qvec)

        fused: dict[uuid.UUID, RetrievedPassage] = {}

        def entry(pid):
            if pid not in fused:
                m = idx.meta[pid]
                fused[pid] = RetrievedPassage(m.passage_id, m.content, m.section, m.category, m.title, m.url)
            return fused[pid]

        for rank, pid in enumerate(bm25, start=1):
            e = entry(pid)
            e.bm25_rank = rank
            e.score += 1.0 / (RRF_K + rank)
        sim_by_id = dict(vector)
        for rank, (pid, sim) in enumerate(vector, start=1):
            e = entry(pid)
            e.vector_rank = rank
            e.score += 1.0 / (RRF_K + rank)
        for e in fused.values():
            e.similarity = sim_by_id.get(e.passage_id, float(idx.matrix[idx.ids.index(e.passage_id)] @ qvec)
                                         if idx.matrix is not None else 0.0)
            if intent and e.category == intent:
                e.score *= 1.0 + self.category_boost

        ranked = sorted(fused.values(), key=lambda e: e.score, reverse=True)[: self.top_k]
        k = self.top_k
        overlap = any(e.bm25_rank and e.vector_rank and e.bm25_rank <= k and e.vector_rank <= k
                      for e in fused.values())
        best = max((s for _, s in vector), default=0.0)
        return RetrievalResult(ranked, best, overlap)
