"""Checks every value before it goes on the form.

Claude understands what the person said; these plain-Python checks make sure
what lands on the form is in the right shape (a mobile number has 10 digits,
an Aadhaar number passes its checksum, a PIN code has 6 digits, and so on).
Error messages come in English and Hindi so they can be read aloud.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Dict, Optional

from .forms import FormField, FormSpec


class Invalid(ValueError):
    def __init__(self, en: str, hi: str):
        super().__init__(en)
        self.en = en
        self.hi = hi

    def message(self, lang: str) -> str:
        return self.hi if lang == "hi" else self.en


@dataclass
class Checked:
    value: str
    warning: Optional[str] = None


# --- Verhoeff checksum, used by Aadhaar numbers -----------------------------

_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5], [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7], [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3], [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]
_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4], [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7], [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]


def verhoeff_ok(digits: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def is_aadhaar(digits: str) -> bool:
    return len(digits) == 12 and digits.isdigit() and digits[0] not in "01" and verhoeff_ok(digits)


def is_mobile(digits: str) -> bool:
    return len(digits) == 10 and digits.isdigit() and digits[0] in "6789"


def mask(field: FormField, value: str) -> str:
    """How a sensitive value is shown on screen and read aloud."""
    if not value:
        return value
    if field.kind == "aadhaar":
        return "XXXX XXXX " + value[-4:]
    if field.kind == "mobile":
        return "XXXXXX" + value[-4:]
    return value


# --- per-kind checks --------------------------------------------------------

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value.translate(_DEVANAGARI_DIGITS))


def _parse_date(value: str) -> date:
    v = value.strip().replace(".", "/").replace("-", "/")
    for fmt in ("%d/%m/%Y", "%Y/%m/%d", "%d/%m/%y"):
        try:
            return datetime.strptime(v, fmt).date()
        except ValueError:
            pass
    raise Invalid("Please give the full date as day, month and year.", "कृपया पूरी तारीख़ बताइए: दिन, महीना और साल।")


def check(field: FormField, raw: str, today: Optional[date] = None) -> Checked:
    """Return the cleaned value, or raise Invalid with a friendly message."""
    value = re.sub(r"\s+", " ", str(raw or "")).strip()
    today = today or date.today()
    if not value:
        raise Invalid(f"{field.label_en} is empty.", f"{field.label_hi} खाली है।")

    k = field.kind
    if k == "name":
        if len(value) < 2 or len(value) > 60 or not re.fullmatch(r"[^\d@#$%^&*_=+<>{}\[\]|\\/]+", value):
            raise Invalid(f"{field.label_en} should be a name, without numbers.", f"{field.label_hi} में सिर्फ़ नाम होना चाहिए, कोई नंबर नहीं।")
        return Checked(value.title() if value.isascii() else value)

    if k in ("text", "address"):
        limit = 200 if k == "address" else 80
        if len(value) > limit:
            raise Invalid(f"{field.label_en} is too long.", f"{field.label_hi} बहुत लंबा है।")
        return Checked(value)

    if k == "mobile":
        d = _digits(value)
        if len(d) == 12 and d.startswith("91"):
            d = d[2:]
        elif len(d) == 11 and d.startswith("0"):
            d = d[1:]
        if not is_mobile(d):
            raise Invalid("A mobile number has 10 digits and starts with 6, 7, 8 or 9.", "मोबाइल नंबर 10 अंकों का होता है और 6, 7, 8 या 9 से शुरू होता है।")
        return Checked(d)

    if k == "pincode":
        d = _digits(value)
        if len(d) != 6 or d[0] == "0":
            raise Invalid("A PIN code has 6 digits.", "पिन कोड 6 अंकों का होता है।")
        return Checked(d)

    if k == "aadhaar":
        d = _digits(value)
        if len(d) != 12:
            raise Invalid("An Aadhaar number has 12 digits.", "आधार नंबर 12 अंकों का होता है।")
        if not is_aadhaar(d):
            raise Invalid("This Aadhaar number doesn't look right. Please check each digit.", "यह आधार नंबर सही नहीं लग रहा। कृपया हर अंक जाँच कर फिर से बताइए।")
        return Checked(d)

    if k == "date":
        dt = _parse_date(value)
        if dt > today:
            raise Invalid("That date is in the future.", "यह तारीख़ आगे की है।")
        if dt.year < today.year - 120:
            raise Invalid("That date is too far in the past.", "यह तारीख़ बहुत पुरानी है।")
        return Checked(dt.strftime("%d/%m/%Y"))

    if k == "number":
        d = _digits(value.split(".")[0])
        if not d:
            raise Invalid(f"{field.label_en} should be a number.", f"{field.label_hi} एक संख्या होनी चाहिए।")
        n = int(d)
        if field.min_value is not None and n < field.min_value or field.max_value is not None and n > field.max_value:
            raise Invalid(f"{field.label_en} doesn't look right: {n}.", f"{field.label_hi} सही नहीं लग रही: {n}।")
        return Checked(str(n))

    if k == "choice":
        for c in field.choices:
            if value.lower() == c.lower():
                return Checked(c)
        raise Invalid(f"{field.label_en} must be one of: {', '.join(field.choices)}.", f"{field.label_hi} इनमें से एक होना चाहिए: {', '.join(field.choices)}।")

    if k == "yesno":
        v = value.lower()
        if v in ("yes", "y", "haan", "han", "ha", "हाँ", "हां", "true"):
            return Checked("Yes")
        if v in ("no", "n", "nahin", "nahi", "नहीं", "false"):
            return Checked("No")
        raise Invalid(f"{field.label_en}: please answer yes or no.", f"{field.label_hi}: कृपया हाँ या नहीं में बताइए।")

    raise ValueError(f"Unknown field kind {k!r}")


def age_on(dob: str, today: Optional[date] = None) -> int:
    born = datetime.strptime(dob, "%d/%m/%Y").date()
    today = today or date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def form_warnings(form: FormSpec, values: Dict[str, str], today: Optional[date] = None) -> list:
    """Checks across fields. These are warnings: the person decides."""
    out = []
    if form.min_age and values.get("date_of_birth"):
        age = age_on(values["date_of_birth"], today)
        if age < form.min_age:
            out.append({
                "en": f"This pension is usually for people aged {form.min_age} or more. The date of birth gives age {age}.",
                "hi": f"यह पेंशन आम तौर पर {form.min_age} साल या उससे ज़्यादा उम्र वालों के लिए है। जन्म तिथि से उम्र {age} साल बनती है।",
            })
    if values.get("has_bank_account") == "No" and form.id == "old_age_pension":
        out.append({
            "en": "Most pensions are paid into a bank or post office account. Ask the office how to open one.",
            "hi": "ज़्यादातर पेंशन बैंक या डाकघर के खाते में आती है। दफ़्तर में पूछिए कि खाता कैसे खुलेगा।",
        })
    return out
