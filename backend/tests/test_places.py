import pytest

from app.places import Gazetteer

g = Gazetteer()


@pytest.mark.parametrize("q, name", [
    ("where is conti", "Unity Hall"),
    ("Where's Conti?", "Unity Hall"),
    ("conti", "Unity Hall"),
    ("how do I get to katanga", "University Hall"),
    ("directions to queens hall", "Queen Elizabeth II Hall"),
    ("Where is the main library?", "Prempeh II Library (Main Library)"),
    ("where is the dean of students office", "Office of the Dean of Students"),
    ("where is knust located", "KNUST main campus"),
    ("where can I find Indece", "Independence Hall"),
])
def test_location_questions(q, name):
    place = g.location_query(q)
    assert place is not None and place.name == name


@pytest.mark.parametrize("q", [
    "How much are the fees for continuing students?",   # "continuing" must not match "conti"
    "Where do I pay my fees at KNUST?",                 # about fees, not directions to campus
    "When is Independence Day?",                        # no location cue
    "What are the entry requirements?",
])
def test_not_location_questions(q):
    assert g.location_query(q) is None


def test_nickname_expansion():
    assert "Unity Hall" in g.expand("how much is accommodation in conti")
    assert g.expand("how much are the fees") == "how much are the fees"


def test_directions_link():
    place = g.location_query("where is conti")
    src = g.sources(place)[0]
    assert src["url"].startswith("https://www.google.com/maps/dir/?api=1&destination=Unity+Hall")


def test_chat_answers_where_is_conti(client):
    r = client.post("/api/chat", json={"message": "where is conti"}).json()
    assert r["status"] == "answered" and r["intent"] == "contacts_locations"
    assert "Unity Hall" in r["answer"] and "google.com/maps" in r["sources"][0]["url"]


def test_follow_up_directions(client):
    first = client.post("/api/chat", json={"message": "Tell me about Unity Hall accommodation"}).json()
    r = client.post("/api/chat", json={"message": "how do I get there?", "session_id": first["session_id"]}).json()
    assert r["status"] == "answered" and "Unity Hall" in r["answer"]
