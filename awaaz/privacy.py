"""Keep Aadhaar and mobile numbers away from the AI model.

Before anything the person says is sent to Claude, long numbers are found
with plain Python and swapped for placeholders like [AADHAAR_1] or
[MOBILE_1]. Claude only decides which field each placeholder belongs in;
the real digits stay in this server's memory and are put back afterwards.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Tuple

from .validate import is_aadhaar, is_mobile

# A run of 10 to 12 digits, possibly split by spaces or hyphens, with an
# optional +91 or 0 in front. Devanagari digits are converted first.
_RUN = re.compile(r"(?<![\d\[])(\+?\s?91[\s-]?|0)?(\d(?:[\s-]?\d){9,11})(?!\d)")
_TOKEN = re.compile(r"\[(AADHAAR|MOBILE)_(\d+)\]")
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


@dataclass
class Vault:
    """The real numbers behind each placeholder, for one form session."""

    secrets: Dict[str, str] = field(default_factory=dict)

    def _put(self, kind: str, digits: str) -> str:
        for token, value in self.secrets.items():
            if value == digits and token.startswith(f"[{kind}_"):
                return token
        n = sum(1 for t in self.secrets if t.startswith(f"[{kind}_")) + 1
        token = f"[{kind}_{n}]"
        self.secrets[token] = digits
        return token

    def redact(self, text: str) -> Tuple[str, int]:
        """Replace Aadhaar and mobile numbers with placeholders.

        Returns the redacted text and how many numbers were hidden.
        """
        text = text.translate(_DEVANAGARI_DIGITS)
        hidden = 0

        def swap(m: re.Match) -> str:
            nonlocal hidden
            prefix, body = m.group(1) or "", m.group(2)
            digits = re.sub(r"\D", "", body)
            if len(digits) == 12 and not prefix and is_aadhaar(digits):
                hidden += 1
                return self._put("AADHAAR", digits)
            if len(digits) == 12 and digits.startswith("91") and is_mobile(digits[2:]):
                hidden += 1
                return self._put("MOBILE", digits[2:])
            if len(digits) == 10 and is_mobile(digits):
                hidden += 1
                return self._put("MOBILE", digits)
            if len(digits) in (11, 12) and digits[0] in "23456789":
                # Looks like an Aadhaar number with a mistake: still hide it.
                hidden += 1
                return self._put("AADHAAR", digits)
            return m.group(0)

        return _RUN.sub(swap, text), hidden

    def restore(self, value: str) -> str:
        """Put the real digits back in place of any placeholder."""
        return _TOKEN.sub(lambda m: self.secrets.get(m.group(0), m.group(0)), value)

    def token_for(self, digits: str) -> str:
        for token, value in self.secrets.items():
            if value == digits:
                return token
        return digits
