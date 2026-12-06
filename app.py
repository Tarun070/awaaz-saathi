"""Awaaz Saathi web app.

Run:  uvicorn app:app --reload   then open http://localhost:8000
"""

from __future__ import annotations

import html
import os
import time
import uuid
from collections import OrderedDict
from pathlib import Path
from typing import Dict

import anthropic
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from awaaz import demo, filler
from awaaz.filler import FillerError, FormSession
from awaaz.forms import FORMS, get_form
from awaaz.prompts import DISPLAY_NAMES, LANGUAGES
from awaaz.validate import Invalid

STATIC = Path(__file__).resolve().parent / "static"
MAX_SESSIONS = 200
SESSION_TTL = 30 * 60  # seconds; a form left alone for 30 minutes is forgotten


def demo_mode() -> bool:
    return os.environ.get("AWAAZ_DEMO_MODE", "0") == "1"


# Everything the person says stays in this process's memory only: never on
# disk, never in logs, and dropped after 30 minutes or on "Forget me".
SESSIONS: "OrderedDict[str, FormSession]" = OrderedDict()

app = FastAPI(title="Awaaz Saathi")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _sweep() -> None:
    now = time.time()
    for sid in [s for s, v in SESSIONS.items() if now - v.updated > SESSION_TTL]:
        del SESSIONS[sid]
    while len(SESSIONS) > MAX_SESSIONS:
        SESSIONS.popitem(last=False)


def _session(sid: str) -> FormSession:
    _sweep()
    session = SESSIONS.get(sid)
    if session is None:
        raise HTTPException(404, "This form is no longer in memory (forms are forgotten after 30 minutes). Please start again.")
    return session


def _api_error(exc: Exception) -> HTTPException:
    if isinstance(exc, FillerError):
        return HTTPException(400, str(exc))
    if isinstance(exc, anthropic.AuthenticationError):
        return HTTPException(503, "No valid Claude API credentials. Run `ant auth login` or set ANTHROPIC_API_KEY, or start with AWAAZ_DEMO_MODE=1.")
    if isinstance(exc, anthropic.RateLimitError):
        return HTTPException(429, "Too many requests right now. Please wait a minute and try again.")
    if isinstance(exc, anthropic.APIConnectionError):
        return HTTPException(502, "Could not reach the Claude API. Check your internet connection.")
    if isinstance(exc, anthropic.APIStatusError):
        return HTTPException(502, f"The Claude API returned an error: {exc.message}")
    if isinstance(exc, TypeError) and "auth" in str(exc).lower():
        return HTTPException(503, "No Claude API credentials found. Run `ant auth login` or set ANTHROPIC_API_KEY, or start with AWAAZ_DEMO_MODE=1.")
    raise exc


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/config")
def config() -> Dict:
    return {
        "demo_mode": demo_mode(),
        "model": filler.MODEL,
        "languages": [{"code": k, "name": DISPLAY_NAMES[k], "speech": v[1]} for k, v in LANGUAGES.items()],
        "forms": [{"id": f.id, "title_en": f.title_en, "title_hi": f.title_hi, "purpose": f.purpose} for f in FORMS.values()],
    }


class StartBody(BaseModel):
    form_id: str
    lang: str = "hi"


@app.post("/api/sessions")
def start(body: StartBody) -> Dict:
    try:
        form = get_form(body.form_id)
    except KeyError:
        raise HTTPException(404, "Unknown form")
    # Demo conversations are scripted in Hindi.
    session = FormSession(form=form, lang="hi" if demo_mode() else body.lang)
    _sweep()
    sid = uuid.uuid4().hex
    SESSIONS[sid] = session
    nxt = demo.step(form.id, 0) if demo_mode() else None
    return {
        "session_id": sid,
        "greeting": session.greeting(),
        "form": session.snapshot(),
        "demo": demo_mode(),
        "demo_next": nxt[0] if nxt else None,
    }


class TurnBody(BaseModel):
    session_id: str
    text: str = ""


@app.post("/api/turn")
def turn(body: TurnBody) -> Dict:
    session = _session(body.session_id)
    try:
        if demo_mode():
            scripted = demo.step(session.form.id, session.demo_step)
            if scripted is None:
                raise FillerError("The demo conversation is over. Tap 'Read it back' or start again. Add an API key to talk freely.")
            say, planned = scripted
            result = filler.take_turn(session, say, scripted=planned)
            session.demo_step += 1
            nxt = demo.step(session.form.id, session.demo_step)
            result["demo_next"] = nxt[0] if nxt else None
        else:
            result = filler.take_turn(session, body.text)
    except Exception as exc:  # noqa: BLE001 - mapped to a friendly HTTP error
        raise _api_error(exc)
    return result


class EditBody(BaseModel):
    session_id: str
    field_id: str
    value: str


@app.post("/api/edit")
def edit(body: EditBody) -> Dict:
    """A typed correction from the screen. Typed values never go to Claude."""
    session = _session(body.session_id)
    f = session.form.get(body.field_id)
    if f is None:
        raise HTTPException(404, "Unknown field")
    if not body.value.strip():
        session.values.pop(f.id, None)
        session.spoken.pop(f.id, None)
        session.confirmed = False
        return {"ok": True, "form": session.snapshot()}
    try:
        filler.set_value(session, f, body.value)
    except Invalid as exc:
        raise HTTPException(400, exc.message(session.lang))
    session.history.append({"role": "person", "text": f"(typed a correction for {f.label_en})"})
    return {"ok": True, "form": session.snapshot()}


@app.get("/api/readback/{sid}")
def readback(sid: str) -> Dict:
    session = _session(sid)
    try:
        return filler.readback(session, use_claude=not demo_mode())
    except Exception as exc:  # noqa: BLE001
        raise _api_error(exc)


@app.post("/api/confirm/{sid}")
def confirm(sid: str) -> Dict:
    session = _session(sid)
    missing = session.form.missing(session.values)
    if missing:
        raise HTTPException(400, "Some required fields are still empty: " + ", ".join(f.label(session.lang) for f in missing))
    session.confirmed = True
    return {"ok": True, "form": session.snapshot()}


@app.delete("/api/sessions/{sid}")
def forget(sid: str) -> Dict:
    SESSIONS.pop(sid, None)
    return {"ok": True}


@app.get("/print/{sid}", response_class=HTMLResponse)
def print_view(sid: str, full: int = 0) -> str:
    """A printable practice copy. Full numbers only when asked for (?full=1)."""
    session = _session(sid)
    form = session.form
    rows = []
    for f in form.fields:
        value = session.values.get(f.id, "") if full else session.shown(f)
        rows.append(
            f"<tr><th>{html.escape(f.label_en)}<br><small>{html.escape(f.label_hi)}</small></th>"
            f"<td>{html.escape(value) or '&nbsp;'}</td></tr>"
        )
    status = "Checked and confirmed by the applicant" if session.confirmed else "NOT YET CONFIRMED by the applicant"
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(form.title_en)} - practice copy</title>
<link rel="stylesheet" href="/static/print.css"></head><body>
<div class="watermark">PRACTICE COPY</div>
<header><h1>{html.escape(form.title_en)}</h1><h2>{html.escape(form.title_hi)}</h2>
<p class="warn">Practice copy made with Awaaz Saathi. This is <b>not</b> an official government form and has not been submitted anywhere.
Copy these answers onto the official form, or show this page at your Common Service Centre (CSC) or the relevant office.</p></header>
<table>{''.join(rows)}</table>
<p class="status">{status}.</p>
<p class="small">{'Full numbers are shown. Keep this page private.' if full else 'Aadhaar and mobile numbers are masked. Use the "show full numbers" option to print them.'}</p>
<p class="noprint"><button onclick="window.print()">Print</button> <a href="?full={0 if full else 1}">{'Hide' if full else 'Show'} full numbers</a></p>
</body></html>"""
