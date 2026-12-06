from types import SimpleNamespace

import pytest

from awaaz import demo, filler
from awaaz.filler import FillerError, FormSession
from awaaz.forms import FORMS, get_form
from awaaz.schema import FieldUpdate, FormTurn


class FakeStream:
    def __init__(self, message):
        self.message = message

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get_final_message(self):
        return self.message


class FakeClient:
    """Records each request and returns a canned turn, so tests need no API key."""

    def __init__(self, parsed, stop_reason="end_turn"):
        self.calls = []
        outer = self
        message = SimpleNamespace(parsed_output=parsed, stop_reason=stop_reason, stop_details=None, content=[])

        class Messages:
            def stream(self, **kwargs):
                outer.calls.append(kwargs)
                return FakeStream(message)

        self.beta = SimpleNamespace(messages=Messages())


def turn(*updates, reply="ठीक है।"):
    return FormTurn(
        updates=[FieldUpdate(field_id=f, value=v, spoken_back=v, heard_as=v, confidence="high") for f, v in updates],
        reply=reply, asking_for=[], unclear=[], wants_to_review=False,
    )


def test_claude_never_sees_aadhaar_or_mobile():
    s = FormSession(form=get_form("address_update"))
    client = FakeClient(turn(("aadhaar_number", "[AADHAAR_1]"), ("mobile", "[MOBILE_1]")))
    r = filler.take_turn(s, "आधार 9999 4105 7058 मोबाइल 9876543210", client=client)
    sent = client.calls[0]["messages"][0]["content"]
    assert "9999" not in sent and "9876543210" not in sent and "[AADHAAR_1]" in sent
    assert s.values["aadhaar_number"] == "999941057058"
    assert s.values["mobile"] == "9876543210"
    assert r["numbers_hidden"] == 2
    assert "9999 4105" not in r["heard"] and "XXXX XXXX 7058" in r["heard"]
    # On the next turn the form shows Claude placeholders, not digits.
    client2 = FakeClient(turn())
    filler.take_turn(s, "आगे बढ़िए", client=client2)
    assert "999941057058" not in client2.calls[0]["messages"][0]["content"]


def test_request_shape():
    s = FormSession(form=get_form("ration_card"), lang="ta")
    client = FakeClient(turn(("head_of_family", "Murugan")))
    filler.take_turn(s, "என் பெயர் முருகன்", client=client)
    call = client.calls[0]
    assert call["model"] == filler.MODEL
    assert call["output_format"] is FormTurn
    assert call["thinking"] == {"type": "adaptive"}
    assert call["fallbacks"] == "default"
    assert "Tamil" in call["messages"][0]["content"]
    assert "temperature" not in call


def test_invalid_values_are_rejected_with_spoken_message():
    s = FormSession(form=get_form("ration_card"))
    client = FakeClient(turn(("pincode", "82300"), ("family_members", "5"), ("not_a_field", "x"), reply="ठीक है।"))
    r = filler.take_turn(s, "पिन 82300, पाँच लोग", client=client)
    assert [a["field_id"] for a in r["accepted"]] == ["family_members"]
    assert r["rejected"][0]["field_id"] == "pincode"
    assert "पिन कोड 6 अंकों" in r["reply"] and "फिर से" in r["reply"]
    assert "pincode" not in s.values
    assert any("not_a_field" in u for u in r["unclear"])


def test_refusal_and_empty_input():
    s = FormSession(form=get_form("ration_card"))
    with pytest.raises(FillerError):
        filler.take_turn(s, "   ")
    with pytest.raises(FillerError):
        filler.take_turn(s, "hello", client=FakeClient(None, stop_reason="refusal"))


@pytest.mark.parametrize("form_id", list(FORMS))
def test_demo_scripts_fill_every_required_field(form_id):
    s = FormSession(form=get_form(form_id))
    for say, planned in demo.script(form_id):
        r = filler.take_turn(s, say, scripted=planned)
        for u in planned.updates:
            assert s.form.get(u.field_id), u.field_id
    assert r["complete"] and r["wants_to_review"]
    rb = filler.readback(s, use_claude=False)
    assert len(rb["lines"]) >= len([f for f in s.form.fields if f.required])
    # Read-back never speaks a full Aadhaar or mobile number.
    for secret in s.vault.secrets.values():
        assert secret not in rb["speak_text"]


def test_readback_other_language_uses_claude():
    from awaaz.schema import ReadbackLines

    s = FormSession(form=get_form("ration_card"), lang="bn")
    filler.set_value(s, s.form.get("head_of_family"), "Rina Das", "রিনা দাস")
    client = FakeClient(ReadbackLines(lines=["নাম: রিনা দাস"], closing_question="সব ঠিক আছে?"))
    rb = filler.readback(s, client=client)
    assert rb["lines"][0]["speak"] == "নাম: রিনা দাস" and rb["closing"] == "সব ঠিক আছে?"
