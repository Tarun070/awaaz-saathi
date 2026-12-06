import asyncio

import mcp_server
from awaaz.schema import FieldUpdate, FormTurn


def test_tools_registered():
    names = {t.name for t in asyncio.run(mcp_server.server.list_tools())}
    assert {"list_forms", "fill_form", "correct_field", "read_back", "check_value", "forget"} <= names


def test_fill_and_correct(monkeypatch):
    def fake_ask(session, redacted, client=None):
        assert "9999" not in redacted
        return FormTurn(updates=[FieldUpdate(field_id="aadhaar_number", value="[AADHAAR_1]", spoken_back="", heard_as="", confidence="high")],
                        reply="ठीक है", asking_for=[], unclear=[], wants_to_review=False)

    monkeypatch.setattr(mcp_server.filler, "ask_claude", fake_ask)
    mcp_server.forget()
    out = mcp_server.fill_form("address_update", "आधार 9999 4105 7058")
    assert "XXXX XXXX 7058" in out and "999941057058" not in out
    assert "Not accepted" in mcp_server.correct_field("address_update", "pincode", "12")
    assert "261001" in mcp_server.correct_field("address_update", "pincode", "261001")
    assert mcp_server.check_value("aadhaar", "9999 4105 7059").startswith("Not valid")
    assert "ration_card" in mcp_server.list_forms()
