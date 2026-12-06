"""The form-filling conversation: one turn at a time.

    person speaks -> numbers hidden (privacy.py) -> Claude picks fields and
    writes a reply (structured output) -> numbers put back -> every value
    checked (validate.py) -> reply read aloud

The web app, the MCP server and the CLI all use FormSession and take_turn.
"""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import anthropic

from .forms import FormField, FormSpec
from .privacy import Vault
from .prompts import LANGUAGES, READBACK_SYSTEM, SYSTEM, language_instruction
from .schema import FormTurn, ReadbackLines
from .validate import Invalid, check, form_warnings, mask

MODEL = os.environ.get("AWAAZ_MODEL", "claude-opus-5-5")
# If a safety classifier declines a request, the API retries it on a
# suitable fallback model inside the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"
MAX_UTTERANCE = 2000


class FillerError(Exception):
    """A problem worth showing to the person as-is."""


RULES = {
    "name": "a person's name; Roman letters",
    "text": "short text; Roman letters",
    "address": "one line; Roman letters",
    "date": "DD/MM/YYYY",
    "mobile": "10 digits starting 6-9 (usually a [MOBILE_n] placeholder)",
    "pincode": "6 digits",
    "aadhaar": "12 digits (usually an [AADHAAR_n] placeholder)",
    "number": "digits only",
    "choice": "exactly one of the options",
    "yesno": "Yes or No",
}

GREETINGS = {
    "bn": "নমস্কার! আমি আওয়াজ সাথী। আসুন একসাথে ফর্মটি পূরণ করি। শুধু মুখে উত্তর বলুন। প্রথমে নাম বলুন।",
    "mr": "नमस्कार! मी आवाज़ साथी. आपण मिळून हा फॉर्म भरूया. फक्त बोलून उत्तरं द्या. आधी नाव सांगा.",
    "ta": "வணக்கம்! நான் ஆவாஸ் சாத்தி. நாம் சேர்ந்து இந்தப் படிவத்தை நிரப்புவோம். பதில்களைப் பேசினால் போதும். முதலில் பெயரைச் சொல்லுங்கள்.",
    "te": "నమస్కారం! నేను ఆవాజ్ సాథీ. మనం కలిసి ఈ ఫారం నింపుదాం. సమాధానాలు మాట్లాడితే చాలు. ముందుగా పేరు చెప్పండి.",
    "gu": "નમસ્તે! હું આવાઝ સાથી છું. આપણે સાથે મળીને આ ફોર્મ ભરીએ. ફક્ત બોલીને જવાબ આપો. પહેલા નામ કહો.",
    "kn": "ನಮಸ್ಕಾರ! ನಾನು ಆವಾಜ್ ಸಾಥಿ. ನಾವು ಒಟ್ಟಿಗೆ ಈ ಫಾರ್ಮ್ ತುಂಬೋಣ. ಉತ್ತರಗಳನ್ನು ಮಾತನಾಡಿದರೆ ಸಾಕು. ಮೊದಲು ಹೆಸರು ಹೇಳಿ.",
    "pa": "ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਮੈਂ ਆਵਾਜ਼ ਸਾਥੀ ਹਾਂ। ਆਓ ਮਿਲ ਕੇ ਇਹ ਫਾਰਮ ਭਰੀਏ। ਬਸ ਬੋਲ ਕੇ ਜਵਾਬ ਦਿਓ। ਪਹਿਲਾਂ ਨਾਮ ਦੱਸੋ।",
}


@dataclass
class FormSession:
    """Everything about one person filling one form. Kept in memory only."""

    form: FormSpec
    lang: str = "hi"
    values: Dict[str, str] = field(default_factory=dict)  # real values, as they go on the form
    spoken: Dict[str, str] = field(default_factory=dict)  # how to read each value aloud
    confidence: Dict[str, str] = field(default_factory=dict)
    vault: Vault = field(default_factory=Vault)
    history: List[Dict[str, str]] = field(default_factory=list)  # redacted text only
    confirmed: bool = False
    demo_step: int = 0
    updated: float = field(default_factory=time.time)

    def __post_init__(self) -> None:
        if self.lang not in LANGUAGES:
            self.lang = "hi"

    # -- what Claude and the screen are allowed to see -------------------

    def shown(self, f: FormField) -> str:
        """A value as shown on screen: sensitive numbers masked."""
        return mask(f, self.values.get(f.id, ""))

    def for_claude(self, f: FormField) -> str:
        """A value as described to Claude: sensitive numbers as placeholders."""
        v = self.values.get(f.id, "")
        return self.vault.token_for(v) if v and f.sensitive else v

    def mask_text(self, text: str) -> str:
        """Turn placeholders in redacted text into masked numbers for display."""
        def show(m: re.Match) -> str:
            digits = self.vault.secrets.get(m.group(0), "")
            return ("XXXX XXXX " if m.group(1) == "AADHAAR" else "XXXXXX") + digits[-4:] if digits else m.group(0)
        return re.sub(r"\[(AADHAAR|MOBILE)_\d+\]", show, text)

    def snapshot(self) -> Dict:
        """The form as the web page shows it."""
        missing = {f.id for f in self.form.missing(self.values)}
        return {
            "form_id": self.form.id,
            "lang": self.lang,
            "fields": [
                {
                    "id": f.id,
                    "label": f.label(self.lang),
                    "label_en": f.label_en,
                    "kind": f.kind,
                    "required": f.required,
                    "choices": list(f.choices),
                    "value": self.shown(f),
                    "spoken": self.spoken.get(f.id, ""),
                    "confidence": self.confidence.get(f.id, ""),
                    "sensitive": f.sensitive,
                    "missing": f.id in missing,
                }
                for f in self.form.fields
            ],
            "missing": [f.id for f in self.form.missing(self.values)],
            "complete": not missing,
            "confirmed": self.confirmed,
            "warnings": [w.get(self.lang, w["en"]) for w in form_warnings(self.form, self.values)],
        }

    def greeting(self) -> str:
        first = self.form.fields[0]
        if self.lang == "hi":
            return (f"नमस्ते! मैं आवाज़ साथी हूँ। हम मिलकर {self.form.title_hi} भरेंगे। "
                    f"आप बस बोलकर जवाब दीजिए। सबसे पहले, {first.label_hi} बताइए।")
        if self.lang in GREETINGS:
            return GREETINGS[self.lang]
        return (f"Namaste! I'm Awaaz Saathi. Let's fill the {self.form.title_en} together. "
                f"Just speak your answers. First, please tell me the {first.label_en.lower()}.")


# --- talking to Claude ---------------------------------------------------------

def _client() -> anthropic.Anthropic:
    # Credentials come from ANTHROPIC_API_KEY or an `ant auth login` profile.
    return anthropic.Anthropic()


def _check_stop(message) -> None:
    if message.stop_reason == "refusal":
        raise FillerError("Claude could not help with this message. Please try saying it another way.")
    if message.stop_reason == "max_tokens":
        raise FillerError("The answer was cut off. Please try a shorter message.")


def _structured(system: str, text: str, output_format, client=None):
    client = client or _client()
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=16000,
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        thinking={"type": "adaptive"},
        # A spoken conversation needs quick answers; each turn is a small extraction.
        output_config={"effort": "low"},
        output_format=output_format,
        betas=[FALLBACK_BETA],
        fallbacks="default",
        messages=[{"role": "user", "content": text}],
    ) as stream:
        message = stream.get_final_message()
    _check_stop(message)
    parsed = message.parsed_output
    if parsed is None:
        raise FillerError("Claude's answer could not be read. Please try again.")
    return parsed


def describe_form(session: FormSession) -> str:
    """The form, as Claude sees it each turn. Sensitive values are placeholders."""
    form = session.form
    lines = [f"Form: {form.title_en}", f"Purpose: {form.purpose}", "", "Fields (id | label | rule | required | current value):"]
    for f in form.fields:
        rule = RULES[f.kind]
        if f.kind == "choice":
            rule += ": " + ", ".join(f.choices)
        if f.hint:
            rule += f". {f.hint}"
        current = session.for_claude(f) or "(empty)"
        lines.append(f"- {f.id} | {f.label_en} | {rule} | {'required' if f.required else 'optional'} | {current}")
    return "\n".join(lines)


def ask_claude(session: FormSession, redacted: str, client=None) -> FormTurn:
    recent = session.history[-8:]
    convo = "\n".join(f"{'Person' if h['role'] == 'person' else 'You'}: {h['text']}" for h in recent) or "(none yet)"
    text = (
        f"{describe_form(session)}\n\n"
        f"Recent conversation:\n{convo}\n\n"
        f"The person's new message (speech-to-text):\n\"\"\"{redacted}\"\"\"\n\n"
        f"{language_instruction(session.lang)}"
    )
    return _structured(SYSTEM, text, FormTurn, client)


# --- applying a turn -------------------------------------------------------------

def _speak_sensitive(f: FormField, value: str, lang: str) -> str:
    last4 = " ".join(value[-4:])
    return f"आख़िरी चार अंक {last4}" if lang == "hi" else f"ending in {last4}"


def _repeat(f: FormField, lang: str) -> str:
    return f"कृपया {f.label_hi} फिर से बताइए।" if lang == "hi" else f"Please tell me the {f.label_en.lower()} again."


def set_value(session: FormSession, f: FormField, raw: str, spoken: str = "", confidence: str = "high") -> str:
    """Check a value and put it on the form. Raises Invalid."""
    checked = check(f, raw)
    session.values[f.id] = checked.value
    session.spoken[f.id] = _speak_sensitive(f, checked.value, session.lang) if f.sensitive else (spoken or checked.value)
    session.confidence[f.id] = confidence
    session.confirmed = False
    return checked.value


def apply_turn(session: FormSession, turn: FormTurn) -> Dict:
    accepted, rejected, unclear = [], [], list(turn.unclear)
    for u in turn.updates:
        f = session.form.get(u.field_id)
        if f is None:
            unclear.append(f"Unknown field {u.field_id!r}")
            continue
        raw = session.vault.restore(u.value)
        try:
            if re.search(r"\[(AADHAAR|MOBILE)_\d+\]", raw):
                raise Invalid("That number was not understood.", "वह नंबर समझ नहीं आया।")
            set_value(session, f, raw, u.spoken_back, u.confidence)
            accepted.append({"field_id": f.id, "label": f.label(session.lang), "value": session.shown(f),
                             "confidence": u.confidence})
        except Invalid as exc:
            msg = exc.message(session.lang)
            rejected.append({"field_id": f.id, "label": f.label(session.lang), "message": msg})

    reply = turn.reply.strip()
    if rejected:
        extra = []
        for r in rejected:
            extra += [r["message"], _repeat(session.form.get(r["field_id"]), session.lang)]
        reply = (reply + " " + " ".join(extra)).strip()
    return {"accepted": accepted, "rejected": rejected, "unclear": unclear, "reply": reply,
            "wants_to_review": turn.wants_to_review}


def take_turn(session: FormSession, utterance: str, client=None, scripted: Optional[FormTurn] = None) -> Dict:
    """One turn: the person said `utterance`. Returns what changed and what to say."""
    utterance = (utterance or "").strip()
    if not utterance:
        raise FillerError("I didn't hear anything. Please try again.")
    if len(utterance) > MAX_UTTERANCE:
        raise FillerError("That message is too long. Please say one or two answers at a time.")

    redacted, hidden = session.vault.redact(utterance)
    turn = scripted if scripted is not None else ask_claude(session, redacted, client)
    result = apply_turn(session, turn)

    session.history.append({"role": "person", "text": redacted})
    session.history.append({"role": "saathi", "text": result["reply"]})
    session.updated = time.time()

    snap = session.snapshot()
    result.update({
        "heard": session.mask_text(redacted),
        "numbers_hidden": hidden,
        "form": snap,
        "complete": snap["complete"],
    })
    result["wants_to_review"] = result["wants_to_review"] or snap["complete"]
    return result


# --- reading the form back ----------------------------------------------------

def readback(session: FormSession, client=None, use_claude: bool = True) -> Dict:
    """Lines to show and read aloud so the person can check every answer."""
    filled = [f for f in session.form.fields if session.values.get(f.id)]
    items = [
        {"field_id": f.id, "label": f.label(session.lang), "value": session.shown(f),
         "speak": f"{f.label(session.lang)}: {session.spoken.get(f.id) or session.shown(f)}"}
        for f in filled
    ]
    if session.lang == "hi":
        closing = "क्या सब कुछ सही है? कुछ बदलना हो तो बोलिए, जैसे: पिन कोड गलत है।"
    elif session.lang == "en" or not use_claude:
        closing = "Is everything correct? To change something, just say what is wrong."
    else:
        # Other languages: ask Claude to phrase the lines in the person's language.
        source = "\n".join(f"{f.label_en}: {session.spoken.get(f.id) or session.shown(f)}" for f in filled)
        text = f"{source}\n\nWrite the lines in {LANGUAGES[session.lang][0]}."
        out: ReadbackLines = _structured(READBACK_SYSTEM, text, ReadbackLines, client)
        for item, line in zip(items, out.lines):
            item["speak"] = line
        closing = out.closing_question
    missing = session.form.missing(session.values)
    return {
        "lines": items,
        "missing": [{"field_id": f.id, "label": f.label(session.lang)} for f in missing],
        "speak_text": " ".join([i["speak"] + "।" if session.lang == "hi" else i["speak"] + "." for i in items] + [closing]),
        "closing": closing,
    }
