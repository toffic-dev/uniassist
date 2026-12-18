import os
import tempfile
from pathlib import Path

# Configure before the app is imported: temporary SQLite database, no external services
_tmp = Path(tempfile.mkdtemp())
os.environ["DATABASE_URL"] = f"sqlite:///{(_tmp / 'test.db').as_posix()}"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["BREVO_API_KEY"] = ""
os.environ["SIMILARITY_THRESHOLD"] = "0.2"
os.environ["JWT_SECRET"] = "test-secret-with-enough-length-1234567890"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import db as dbmod  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.ingest.service import index_source  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Admin, Source  # noqa: E402
from app.nlp.classifier import Prediction  # noqa: E402
from app.nlp.embedder import HashEmbedder  # noqa: E402
from app.nlp.llm import ExtractiveAdapter  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.state import build_state  # noqa: E402

FEES_TEXT = [
    ("Fees for 2026/2027", "Freshers on the regular programme pay academic facility user fees of GH¢2,500 per "
     "year. Fees can be paid at any branch of the approved banks or by mobile money through the student portal. "
     "The deadline for paying fees is the end of the fourth week of the first semester."),
    ("Fees for 2026/2027", "International students pay their fees in US dollars according to the international "
     "fee schedule published by the Finance Office."),
]
HALLS_TEXT = [
    ("Halls of residence", "Accommodation in the halls of residence is allocated to first-year students through "
     "the online accommodation portal. Students may also live in private hostels around the campus. "
     "Unity Hall and Africa Hall are two of the halls of residence on the main campus."),
]

ICT_TEXT = [
    ("Student email and Wi-Fi", "Every student receives a university email account and access to the campus Wi-Fi "
     "network. Activate your account on the UITS self-service page with your student ID. Forgotten portal "
     "passwords can be reset at the UITS help desk."),
]


class KeywordClassifier:
    """Deterministic stand-in for the trained model."""
    ready = True

    def predict(self, text):
        t = text.lower()
        if t.strip() in ("hi", "hello"):
            return Prediction("greetings", 0.99)
        if "weather" in t or "joke" in t:
            return Prediction("out_of_scope", 0.95)
        if "fee" in t or "pay" in t:
            return Prediction("fees_payments", 0.9)
        if "hall" in t or "accommodation" in t:
            return Prediction("accommodation_halls", 0.9)
        return Prediction("admission_requirements", 0.5)


@pytest.fixture()
def state():
    get_settings.cache_clear()
    dbmod.Base.metadata.drop_all(dbmod.engine)
    dbmod.init_db()
    st = build_state(get_settings(), embedder=HashEmbedder(), classifier=KeywordClassifier(),
                     llm=ExtractiveAdapter())
    with dbmod.SessionLocal() as db:
        db.add(Admin(full_name="Test Admin", email="admin@test.org", password_hash=hash_password("password1234"),
                     role="admin"))
        for title, url, cat, blocks in [("Fees", "https://example.org/fees", "fees_payments", FEES_TEXT),
                                        ("Halls", "https://example.org/halls", "accommodation_halls", HALLS_TEXT),
                                        ("ICT", "https://example.org/ict", "ict_services", ICT_TEXT)]:
            src = Source(title=title, url=url, doc_type="html", category=cat)
            db.add(src)
            db.commit()
            index_source(db, src, st.embedder, size=60, overlap=10, blocks=blocks)
    return st


@pytest.fixture()
def client(state):
    with TestClient(create_app(state)) as c:
        yield c


@pytest.fixture()
def token(client):
    r = client.post("/api/admin/auth/login", json={"email": "admin@test.org", "password": "password1234"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
