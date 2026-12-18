"""Command-line tasks.

    python -m app.cli init-db
    python -m app.cli create-admin --email you@knust.edu.gh --name "Your Name" [--role admin|editor]
    python -m app.cli import-sources ../../knowledge_base/sources_initial.csv
    python -m app.cli index [--failed-only]
    python -m app.cli import-intents data/intents_seed.csv
    python -m app.cli ask "What are the entry requirements for Computer Science?"
"""
import argparse
import csv
import getpass
import sys

from sqlalchemy import delete, select

from . import db as dbmod
from .config import get_settings
from .intents import INTENTS, TOPICAL_INTENTS
from .models import Admin, IntentExample, Source


def cmd_init_db(_):
    dbmod.init_db()
    print("Database tables are ready.")


def cmd_create_admin(a):
    dbmod.init_db()
    password = a.password or getpass.getpass("Password (min 10 characters): ")
    if len(password) < 10:
        sys.exit("Password must be at least 10 characters.")
    from .security import hash_password
    with dbmod.SessionLocal() as db:
        existing = db.scalar(select(Admin).where(Admin.email == a.email.lower()))
        if existing:
            existing.password_hash, existing.full_name, existing.role = hash_password(password), a.name, a.role
            print("Updated administrator", a.email)
        else:
            db.add(Admin(full_name=a.name, email=a.email.lower(), password_hash=hash_password(password),
                         role=a.role))
            print("Created administrator", a.email)
        db.commit()


def cmd_import_sources(a):
    dbmod.init_db()
    added = skipped = 0
    with dbmod.SessionLocal() as db, open(a.csv, encoding="utf-8-sig") as f:
        known = set(db.scalars(select(Source.url)))
        for row in csv.DictReader(f):
            url, cat = row["url"].strip(), row["category"].strip()
            if url in known or cat not in TOPICAL_INTENTS:
                skipped += 1
                continue
            db.add(Source(title=row["title"].strip()[:255], url=url, doc_type=row.get("doc_type", "html").strip(),
                          category=cat, status="indexing"))
            known.add(url)
            added += 1
        db.commit()
    print(f"Added {added} sources, skipped {skipped} (already present or unknown category).")
    print("Now run:  python -m app.cli index")


def cmd_index(a):
    from .ingest.extract import ExtractionError
    from .ingest.service import index_source
    from .nlp.embedder import Embedder

    s = get_settings()
    dbmod.init_db()
    embedder = Embedder(s.embedding_model)
    with dbmod.SessionLocal() as db:
        q = select(Source).where(Source.status != "disabled")
        if a.failed_only:
            q = q.where(Source.status.in_(["failed", "indexing"]))
        sources = list(db.scalars(q.order_by(Source.category)))
        ok = failed = total = 0
        for i, src in enumerate(sources, 1):
            try:
                n = index_source(db, src, embedder, s.chunk_words, s.chunk_overlap_words)
                ok += 1
                total += n
                print(f"[{i}/{len(sources)}] OK     {n:4d} passages  {src.title[:70]}")
            except ExtractionError as e:
                failed += 1
                print(f"[{i}/{len(sources)}] FAILED {str(e)[:90]}")
    print(f"\nIndexed {ok} sources ({total} passages); {failed} failed.")


def cmd_import_intents(a):
    dbmod.init_db()
    with dbmod.SessionLocal() as db, open(a.csv, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
        bad = [r for r in rows if r["intent"] not in INTENTS]
        if bad:
            sys.exit(f"{len(bad)} rows have an unknown intent, e.g. {bad[0]}")
        if a.replace:
            db.execute(delete(IntentExample))
        for r in rows:
            db.add(IntentExample(text=r["text"].strip(), intent=r["intent"], origin=r.get("origin", "paraphrase"),
                                 split=r.get("split", "train")))
        db.commit()
    print(f"Imported {len(rows)} labelled questions.")


def cmd_ask(a):
    from .state import build_state
    s = get_settings()
    dbmod.init_db()
    st = build_state(s)
    with dbmod.SessionLocal() as db:
        st.retriever.rebuild(db)
        _, r = st.pipeline.answer(db, None, a.question)
    print(f"status: {r.status}   intent: {r.intent} ({r.confidence})")
    print(r.answer)
    for src in r.sources:
        print(" -", src["title"], src["url"])


def main():
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db").set_defaults(fn=cmd_init_db)
    c = sub.add_parser("create-admin")
    c.add_argument("--email", required=True)
    c.add_argument("--name", required=True)
    c.add_argument("--role", choices=["admin", "editor"], default="admin")
    c.add_argument("--password", help="omit to be prompted")
    c.set_defaults(fn=cmd_create_admin)
    c = sub.add_parser("import-sources")
    c.add_argument("csv")
    c.set_defaults(fn=cmd_import_sources)
    c = sub.add_parser("index")
    c.add_argument("--failed-only", action="store_true")
    c.set_defaults(fn=cmd_index)
    c = sub.add_parser("import-intents")
    c.add_argument("csv")
    c.add_argument("--replace", action="store_true")
    c.set_defaults(fn=cmd_import_intents)
    c = sub.add_parser("ask")
    c.add_argument("question")
    c.set_defaults(fn=cmd_ask)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
