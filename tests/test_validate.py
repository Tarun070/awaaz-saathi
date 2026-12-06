from datetime import date

import pytest

from awaaz.forms import FORMS, FormField
from awaaz.validate import Invalid, age_on, check, form_warnings, is_aadhaar, mask

F = lambda kind, **kw: FormField("x", "X", "एक्स", kind, **kw)  # noqa: E731


def test_aadhaar_checksum():
    assert is_aadhaar("999941057058")
    assert not is_aadhaar("999941057059")  # one digit changed
    assert not is_aadhaar("123456789012")  # cannot start with 1
    assert check(F("aadhaar"), "9999 4105 7058").value == "999941057058"
    with pytest.raises(Invalid):
        check(F("aadhaar"), "9999 4105 705")


@pytest.mark.parametrize("raw", ["9876543210", "+91 98765 43210", "098765-43210", "९८७६५४३२१०"])
def test_mobile_formats(raw):
    assert check(F("mobile"), raw).value == "9876543210"


@pytest.mark.parametrize("raw", ["987654321", "5876543210", "abc"])
def test_bad_mobile(raw):
    with pytest.raises(Invalid) as e:
        check(F("mobile"), raw)
    assert "10" in e.value.hi


def test_pincode_and_date():
    assert check(F("pincode"), "261 001").value == "261001"
    with pytest.raises(Invalid):
        check(F("pincode"), "061001")
    today = date(2026, 12, 5)
    assert check(F("date"), "1-1-1958", today).value == "01/01/1958"
    assert check(F("date"), "1958-01-01", today).value == "01/01/1958"
    with pytest.raises(Invalid):
        check(F("date"), "01/01/2030", today)
    with pytest.raises(Invalid):
        check(F("date"), "sometime", today)


def test_choice_yesno_number_name():
    assert check(F("choice", choices=("APL", "BPL")), "bpl").value == "BPL"
    with pytest.raises(Invalid):
        check(F("choice", choices=("APL", "BPL")), "gold")
    assert check(F("yesno"), "हाँ").value == "Yes"
    assert check(F("number", min_value=1, max_value=30), "5").value == "5"
    with pytest.raises(Invalid):
        check(F("number", min_value=1, max_value=30), "45")
    assert check(F("name"), "ramesh kumar").value == "Ramesh Kumar"
    with pytest.raises(Invalid):
        check(F("name"), "Ramesh 123")


def test_mask_and_warnings():
    form = FORMS["old_age_pension"]
    assert mask(form.get("aadhaar_number"), "999941057058") == "XXXX XXXX 7058"
    assert mask(form.get("mobile"), "9876543210") == "XXXXXX3210"
    today = date(2026, 12, 5)
    assert age_on("06/12/1966", today) == 59
    assert form_warnings(form, {"date_of_birth": "06/12/1966"}, today)
    assert not form_warnings(form, {"date_of_birth": "01/01/1958"}, today)
