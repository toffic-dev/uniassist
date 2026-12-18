import uuid

from app.ingest.chunk import chunk_blocks
from app.nlp.classifier import is_greeting
from app.nlp.llm import LLMAnswer, LLMError
from app.nlp.text import normalise


def ask(client, message, session_id=None):
    r = client.post("/api/chat", json={"message": message, "session_id": session_id})
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- units
def test_normalise_expands_abbreviations():
    assert "west african senior school certificate examination" in normalise("WASSCE grades?")


def test_greeting_rule():
    assert is_greeting(normalise("Good morning"))
    assert is_greeting(normalise("ok thanks"))
    assert not is_greeting(normalise("hi, how much are the fees"))


def test_chunking_overlap_and_sections():
    blocks = [("A", " ".join(f"a{i}" for i in range(100))), ("B", " ".join(f"b{i}" for i in range(40)))]
    chunks = chunk_blocks(blocks, size=50, overlap=10, min_words=5)
    assert all(c.words <= 50 for c in chunks)
    assert chunks[1].content.split()[:10] == chunks[0].content.split()[-10:]  # overlap carried over
    assert chunks[-1].section == "B"
    assert sum(1 for c in chunks if c.content.startswith("b0")) == 1  # new section starts a new passage


# ---------------------------------------------------------------- UC-01 flows
def test_greeting(client):
    r = ask(client, "hi")
    assert r["status"] == "greeting" and r["suggestions"]


def test_answer_with_sources(client):
    r = ask(client, "How can I pay my fees? Is mobile money accepted?")
    assert r["status"] == "answered", r
    assert r["sources"][0]["url"] == "https://example.org/fees"
    assert "mobile money" in r["answer"].lower()
    assert r["intent"] == "fees_payments"


def test_out_of_scope_is_referred(client):
    r = ask(client, "tell me a joke about the weather")
    assert r["status"] == "referred" and r["referral"]["enquiry_form"] is True
    assert r["sources"] == []


def test_weak_evidence_is_referred(client):
    r = ask(client, "quantum chromodynamics lattice simulations")
    assert r["status"] == "referred"


def test_invalid_citation_is_referred(client, state):
    class BadCitations:
        name = "fake"
        def generate(self, *a):
            return LLMAnswer(True, "Some answer", ["P99"])
        def rewrite(self, q, h):
            return q
    state.pipeline.llm = BadCitations()
    assert ask(client, "How do I pay fees by mobile money?")["status"] == "referred"


def test_model_abstention_is_referred(client, state):
    class Abstains:
        name = "fake"
        def generate(self, *a):
            return LLMAnswer(False, "", [])
        def rewrite(self, q, h):
            return q
    state.pipeline.llm = Abstains()
    assert ask(client, "How do I pay fees by mobile money?")["status"] == "referred"


def test_llm_failure_returns_error(client, state):
    class Broken:
        name = "fake"
        def generate(self, *a):
            raise LLMError("timeout")
        def rewrite(self, q, h):
            return q
    state.pipeline.llm = Broken()
    assert ask(client, "How do I pay fees by mobile money?")["status"] == "error"


def test_follow_up_is_rewritten(client):
    first = ask(client, "Which halls of residence are on the main campus?")
    second = ask(client, "how do I apply for it?", first["session_id"])
    assert second["standalone_question"] and "halls" in second["standalone_question"].lower()


def test_validation_rejects_empty_and_long(client):
    assert client.post("/api/chat", json={"message": "   "}).status_code == 422
    assert client.post("/api/chat", json={"message": "x" * 501}).status_code == 422


# ---------------------------------------------------------------- sessions, feedback, enquiries
def test_history_feedback_and_clear(client):
    r = ask(client, "How do I pay my fees with mobile money?")
    sid, mid = r["session_id"], r["message_id"]
    msgs = client.get(f"/api/sessions/{sid}/messages").json()
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    assert msgs[1]["sources"]

    assert client.post(f"/api/messages/{mid}/feedback", json={"session_id": sid, "rating": -1,
                                                              "comment": "too short"}).status_code == 204
    # rating from another session is rejected
    assert client.post(f"/api/messages/{mid}/feedback",
                       json={"session_id": str(uuid.uuid4()), "rating": 1}).status_code == 404
    assert client.get(f"/api/sessions/{sid}/messages").json()[1]["rating"] == -1

    assert client.delete(f"/api/sessions/{sid}").status_code == 204
    assert client.get(f"/api/sessions/{sid}/messages").json() == []


def test_enquiry(client):
    r = client.post("/api/enquiries", json={"name": "Ama", "email": "ama@example.com",
                                            "question": "When will admission lists be released?"})
    assert r.status_code == 201 and r.json()["status"] == "open"
    bad = client.post("/api/enquiries", json={"name": "Ama", "email": "not-an-email", "question": "Hello there"})
    assert bad.status_code == 422


def test_health(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["passages_indexed"] > 0
