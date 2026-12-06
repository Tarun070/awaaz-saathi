import pytest
from fastapi.testclient import TestClient

import app as webapp
from awaaz.schema import FieldUpdate, FormTurn


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("AWAAZ_DEMO_MODE", "1")
    return TestClient(webapp.app)


def test_index_and_config(client):
    assert "Awaaz Saathi" in client.get("/").text
    cfg = client.get("/api/config").json()
    assert cfg["demo_mode"] is True
    assert {f["id"] for f in cfg["forms"]} == {"address_update", "ration_card", "old_age_pension"}
    assert any(l["speech"] == "hi-IN" for l in cfg["languages"])


def test_full_demo_flow(client):
    s = client.post("/api/sessions", json={"form_id": "address_update", "lang": "hi"}).json()
    sid = s["session_id"]
    assert s["demo_next"]
    while True:
        r = client.post("/api/turn", json={"session_id": sid, "text": ""})
        if r.status_code != 200:
            break
        body = r.json()
    assert body["complete"]
    rb = client.get(f"/api/readback/{sid}").json()
    assert rb["lines"] and not rb["missing"]
    assert client.post(f"/api/confirm/{sid}").json()["form"]["confirmed"]
    masked = client.get(f"/print/{sid}").text
    assert "PRACTICE COPY" in masked and "999922114384" not in masked and "XXXX XXXX 4384" in masked
    assert "999922114384" in client.get(f"/print/{sid}?full=1").text
    assert client.delete(f"/api/sessions/{sid}").json()["ok"]
    assert client.get(f"/api/readback/{sid}").status_code == 404


def test_edit_validates_and_never_calls_claude(client, monkeypatch):
    monkeypatch.setattr(webapp.filler, "ask_claude", lambda *a, **k: pytest.fail("Claude called"))
    sid = client.post("/api/sessions", json={"form_id": "ration_card"}).json()["session_id"]
    bad = client.post("/api/edit", json={"session_id": sid, "field_id": "mobile", "value": "12345"})
    assert bad.status_code == 400 and "मोबाइल" in bad.json()["detail"]
    ok = client.post("/api/edit", json={"session_id": sid, "field_id": "mobile", "value": "9876543210"}).json()
    field = next(f for f in ok["form"]["fields"] if f["id"] == "mobile")
    assert field["value"] == "XXXXXX3210"


def test_confirm_needs_all_fields(client):
    sid = client.post("/api/sessions", json={"form_id": "ration_card"}).json()["session_id"]
    assert client.post(f"/api/confirm/{sid}").status_code == 400


def test_unknown_form_and_session(client):
    assert client.post("/api/sessions", json={"form_id": "nope"}).status_code == 404
    assert client.post("/api/turn", json={"session_id": "nope", "text": "x"}).status_code == 404


def test_live_mode_uses_filler(monkeypatch):
    monkeypatch.setenv("AWAAZ_DEMO_MODE", "0")
    seen = {}

    def fake_ask(session, redacted, client=None):
        seen["text"] = redacted
        return FormTurn(updates=[FieldUpdate(field_id="mobile", value="[MOBILE_1]", spoken_back="", heard_as="", confidence="high")],
                        reply="ধন্যবাদ", asking_for=[], unclear=[], wants_to_review=False)

    monkeypatch.setattr(webapp.filler, "ask_claude", fake_ask)
    c = TestClient(webapp.app)
    sid = c.post("/api/sessions", json={"form_id": "ration_card", "lang": "bn"}).json()["session_id"]
    r = c.post("/api/turn", json={"session_id": sid, "text": "আমার নম্বর 9876543210"}).json()
    assert seen["text"] == "আমার নম্বর [MOBILE_1]"
    assert r["accepted"][0]["value"] == "XXXXXX3210"
