"""Demo mode: scripted, fictional conversations, so anyone can try the whole
app (voice, privacy masking, validation, read-back) without an API key.

The scripted turns go through exactly the same redaction, validation and
read-back code as live turns; only the Claude call is replaced.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import List, Optional, Tuple

from .schema import FormTurn

DEMO_DIR = Path(__file__).resolve().parent.parent / "samples" / "demo"


@lru_cache(maxsize=None)
def script(form_id: str) -> List[Tuple[str, FormTurn]]:
    path = DEMO_DIR / f"{form_id}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return [(s["say"], FormTurn.model_validate(s["turn"])) for s in data["steps"]]


def step(form_id: str, index: int) -> Optional[Tuple[str, FormTurn]]:
    steps = script(form_id)
    return steps[index] if index < len(steps) else None
