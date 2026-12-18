"""Evaluate retrieval with Hit@k and Mean Reciprocal Rank (Proposal 9.3.3).

    python -m ml.evaluate_retrieval data/retrieval_eval.csv

The CSV has columns: question, relevant_url. A retrieved passage counts as correct when it comes from
the source with that URL (use "|" to separate several acceptable URLs). Keyword-only (BM25), vector-only
and hybrid (RRF) retrieval are compared. Results go to reports/retrieval_eval.json.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

KS = (1, 3, 5, 10)


def score(ranked_urls: list[str], relevant: set[str]) -> tuple[dict, float]:
    first = next((i for i, u in enumerate(ranked_urls, 1) if u in relevant), None)
    hits = {f"hit@{k}": int(first is not None and first <= k) for k in KS}
    return hits, (1.0 / first if first else 0.0)


def main():
    from app import db as dbmod
    from app.config import get_settings
    from app.nlp.classifier import IntentClassifier
    from app.nlp.embedder import Embedder
    from app.nlp.retriever import HybridRetriever

    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    a = ap.parse_args()
    s = get_settings()
    rows = list(csv.DictReader(open(a.csv, encoding="utf-8-sig")))
    retriever = HybridRetriever(Embedder(s.embedding_model), top_k=max(KS), category_boost=s.category_boost,
                                use_pgvector=s.is_postgres)
    clf = IntentClassifier(s.intent_model_path)
    totals = {m: {**{f"hit@{k}": 0 for k in KS}, "mrr": 0.0} for m in ("bm25", "vector", "hybrid")}
    with dbmod.SessionLocal() as db:
        retriever.rebuild(db)
        idx = retriever._index
        for r in rows:
            relevant = {u.strip() for u in r["relevant_url"].split("|")}
            q = r["question"]
            bm25 = [idx.meta[i].url for i in retriever._bm25_ranking(idx, q)]
            vec = [idx.meta[i].url for i, _ in retriever._vector_ranking(db, idx, retriever.embedder.embed_one(q))]
            hyb = [p.url for p in retriever.search(db, q, clf.predict(q).intent).passages]
            for name, urls in (("bm25", bm25), ("vector", vec), ("hybrid", hyb)):
                hits, rr = score(urls, relevant)
                for k, v in hits.items():
                    totals[name][k] += v
                totals[name]["mrr"] += rr
    n = max(len(rows), 1)
    report = {m: {k: round(v / n, 4) for k, v in t.items()} for m, t in totals.items()}
    report["questions"] = len(rows)
    print(json.dumps(report, indent=2))
    (BACKEND / "reports").mkdir(exist_ok=True)
    (BACKEND / "reports" / "retrieval_eval.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
