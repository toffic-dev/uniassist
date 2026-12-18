import app.ingest.service as ingest_service
from tests.conftest import HALLS_TEXT


def test_admin_requires_token(client):
    assert client.get("/api/admin/sources").status_code == 401
    assert client.get("/api/admin/sources", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_login_rejects_wrong_password(client):
    r = client.post("/api/admin/auth/login", json={"email": "admin@test.org", "password": "wrong-password"})
    assert r.status_code == 401


def test_list_and_disable_source(client, token, state):
    sources = client.get("/api/admin/sources", headers=token).json()
    assert {s["category"] for s in sources} == {"fees_payments", "accommodation_halls", "ict_services"}
    fees = next(s for s in sources if s["category"] == "fees_payments")
    assert fees["status"] == "active" and fees["passage_count"] > 0

    before = state.retriever.size
    r = client.patch(f"/api/admin/sources/{fees['source_id']}", json={"status": "disabled"}, headers=token)
    assert r.status_code == 200 and r.json()["status"] == "disabled"
    assert state.retriever.size == before - fees["passage_count"]  # excluded from retrieval immediately
    chat = client.post("/api/chat", json={"message": "How do I pay fees by mobile money?"}).json()
    assert all(s["url"] != fees["url"] for s in chat["sources"])


def test_add_source_indexes_in_background(client, token, monkeypatch):
    monkeypatch.setattr(ingest_service, "extract", lambda url, doc_type: HALLS_TEXT * 3)
    r = client.post("/api/admin/sources", headers=token, json={
        "title": "Hostels", "url": "https://example.org/hostels", "doc_type": "html",
        "category": "accommodation_halls"})
    assert r.status_code == 201
    src = next(s for s in client.get("/api/admin/sources", headers=token).json() if s["title"] == "Hostels")
    assert src["status"] == "active" and src["passage_count"] > 0
    dup = client.post("/api/admin/sources", headers=token, json={
        "title": "Again", "url": "https://example.org/hostels", "doc_type": "html", "category": "accommodation_halls"})
    assert dup.status_code == 409


def test_failed_source(client, token, monkeypatch):
    def boom(url, doc_type):
        raise RuntimeError("404 Not Found")
    monkeypatch.setattr(ingest_service, "extract", boom)
    client.post("/api/admin/sources", headers=token, json={
        "title": "Broken", "url": "https://example.org/broken", "doc_type": "html", "category": "programmes"})
    src = next(s for s in client.get("/api/admin/sources", headers=token).json() if s["title"] == "Broken")
    assert src["status"] == "failed"


def test_bad_category_rejected(client, token):
    r = client.post("/api/admin/sources", headers=token, json={
        "title": "X", "url": "https://example.org/x", "doc_type": "html", "category": "greetings"})
    assert r.status_code == 422


def test_enquiry_reply_flow(client, token):
    client.post("/api/enquiries", json={"name": "Kofi", "email": "kofi@example.com",
                                        "question": "Can I defer my admission?"})
    open_ = client.get("/api/admin/enquiries?status=open", headers=token).json()
    assert len(open_) == 1
    eid = open_[0]["enquiry_id"]
    r = client.patch(f"/api/admin/enquiries/{eid}", headers=token, json={"reply": "Yes, write to the Registrar."})
    assert r.status_code == 200 and r.json()["status"] == "answered" and r.json()["replied_at"]
    assert client.get("/api/admin/enquiries?status=open", headers=token).json() == []


def test_feedback_review_and_analytics(client, token):
    a = client.post("/api/chat", json={"message": "How do I pay my fees with mobile money?"}).json()
    client.post("/api/chat", json={"message": "tell me a joke", "session_id": a["session_id"]})
    client.post(f"/api/messages/{a['message_id']}/feedback", json={"session_id": a["session_id"], "rating": -1})

    fb = client.get("/api/admin/feedback?rating=-1&reviewed=false", headers=token).json()
    assert len(fb) == 1 and fb[0]["question"].startswith("How do I pay")
    assert client.patch(f"/api/admin/feedback/{fb[0]['feedback_id']}", headers=token,
                        json={"reviewed": True}).status_code == 204
    assert client.get("/api/admin/feedback?reviewed=false", headers=token).json() == []

    s = client.get("/api/admin/analytics/summary", headers=token).json()
    assert s["questions"] == 2 and s["answers"] == 2
    assert s["abstention_rate"] == 0.5
    assert s["ratings"]["not_helpful"] == 1
    assert s["unanswered"][0]["question"] == "tell me a joke"
    assert {i["intent"] for i in s["top_intents"]} == {"fees_payments", "out_of_scope"}
