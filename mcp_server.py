"""Awaaz Saathi as an MCP server.

Add it to Claude Desktop or Claude Code, then say things like
"Help my grandmother fill the old-age pension form. She says: ...".

Claude Code:     claude mcp add awaaz-saathi -- python /path/to/awaaz-saathi/mcp_server.py
Claude Desktop:  see README.md for the JSON config.

The tools keep one form session per form id in memory, so a conversation can
fill a form over several calls. Nothing is written to disk.
"""

from __future__ import annotations

from typing import Dict

from mcp.server.mcpserver import MCPServer

from awaaz import filler
from awaaz.filler import FillerError, FormSession
from awaaz.forms import FORMS, get_form
from awaaz.prompts import LANGUAGES
from awaaz.validate import Invalid, check

server = MCPServer(
    name="awaaz-saathi",
    instructions=(
        "Tools to fill practice Indian government forms (address update, ration card, old-age pension) "
        "from what a person says in their own language. Aadhaar and mobile numbers are hidden from the "
        "model before extraction and every value is validated. Nothing is submitted anywhere. "
        f"Form ids: {', '.join(FORMS)}. Language codes: {', '.join(LANGUAGES)}."
    ),
)

SESSIONS: Dict[str, FormSession] = {}


def _session(form_id: str, language: str) -> FormSession:
    form = get_form(form_id)
    s = SESSIONS.get(form_id)
    if s is None or s.lang != language:
        s = SESSIONS[form_id] = FormSession(form=form, lang=language)
    return s


def _form_markdown(s: FormSession) -> str:
    lines = [f"**{s.form.title_en}**", ""]
    for f in s.form.fields:
        v = s.shown(f) or "_(empty)_"
        flag = " (please confirm)" if s.confidence.get(f.id) == "low" else ""
        lines.append(f"- {f.label_en}{'' if f.required else ' (optional)'}: {v}{flag}")
    missing = s.form.missing(s.values)
    lines.append("")
    lines.append("Still needed: " + ", ".join(f.label_en for f in missing) if missing else "All required fields are filled.")
    lines.append("")
    lines.append("_Practice copy only. Not an official form; nothing has been submitted._")
    return "\n".join(lines)


@server.tool()
def list_forms() -> str:
    """List the practice forms Awaaz Saathi can fill, with their fields."""
    out = []
    for form in FORMS.values():
        fields = ", ".join(f"{f.label_en}{'' if f.required else ' (optional)'}" for f in form.fields)
        out.append(f"- `{form.id}`: {form.title_en}. {form.purpose} Fields: {fields}.")
    return "\n".join(out)


@server.tool()
def fill_form(form_id: str, what_the_person_said: str, language: str = "hi") -> str:
    """Fill fields of a practice form from what the person said, in any Indian language.

    Call it again with more of what they say to continue the same form.
    Returns what was filled, anything rejected by the checks, what to ask
    next (in the person's language) and the form so far.

    Args:
        form_id: address_update, ration_card or old_age_pension.
        what_the_person_said: Their words, as spoken or typed.
        language: hi, en, bn, mr, ta, te, gu, kn or pa.
    """
    s = _session(form_id, language)
    r = filler.take_turn(s, what_the_person_said)
    parts = [f"**Say to the person:** {r['reply']}", ""]
    if r["numbers_hidden"]:
        parts.append(f"(Privacy: {r['numbers_hidden']} Aadhaar/mobile number(s) were hidden from the model and filled locally.)")
    if r["rejected"]:
        parts.append("**Rejected by the checks:** " + "; ".join(f"{x['label']}: {x['message']}" for x in r["rejected"]))
    parts += ["", _form_markdown(s)]
    return "\n".join(parts)


@server.tool()
def correct_field(form_id: str, field_id: str, value: str) -> str:
    """Set one field directly (for a correction). The value is checked but not sent to any model.

    Args:
        form_id: The form.
        field_id: The field id, e.g. pincode, mobile, date_of_birth.
        value: The corrected value.
    """
    s = SESSIONS.get(form_id) or _session(form_id, "hi")
    f = s.form.get(field_id)
    if f is None:
        raise FillerError(f"Unknown field {field_id!r}. Fields: {', '.join(x.id for x in s.form.fields)}")
    try:
        filler.set_value(s, f, value)
    except Invalid as exc:
        return f"Not accepted: {exc.en}"
    return _form_markdown(s)


@server.tool()
def read_back(form_id: str) -> str:
    """The lines to read aloud to the person so they can check every answer."""
    s = SESSIONS.get(form_id)
    if s is None:
        return "That form has not been started."
    r = filler.readback(s)
    return "\n".join(f"- {line['speak']}" for line in r["lines"]) + f"\n\n{r['closing']}"


@server.tool()
def check_value(kind: str, value: str) -> str:
    """Check one value: kind is one of mobile, aadhaar, pincode, date, name.

    Uses the same rules as the forms (Aadhaar checksum, 10-digit mobile, and so on).
    """
    from awaaz.forms import FormField

    try:
        out = check(FormField("x", kind, kind, kind), value)
    except Invalid as exc:
        return f"Not valid: {exc.en}"
    except ValueError as exc:
        return str(exc)
    return f"Valid: {out.value}"


@server.tool()
def forget(form_id: str = "") -> str:
    """Forget a form's answers (or every form if no id is given)."""
    if form_id:
        SESSIONS.pop(form_id, None)
    else:
        SESSIONS.clear()
    return "Forgotten."


@server.prompt()
def help_fill(form_id: str = "ration_card", language: str = "hi") -> str:
    """Help someone fill a form by talking to them in their language."""
    return (
        f"Help me fill the `{form_id}` practice form. Talk to me in language `{language}`, one or two questions "
        "at a time. Pass everything I say to fill_form, tell me its reply, and when the form is complete use "
        "read_back and ask me to confirm."
    )


if __name__ == "__main__":
    server.run()
