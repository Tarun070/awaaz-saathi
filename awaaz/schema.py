"""The structured answer Claude returns for every turn of the conversation.

These Pydantic models are passed to the Claude API as a JSON schema
(structured outputs), so every turn comes back in exactly this shape.
"""

from __future__ import annotations

from typing import List, Literal

from pydantic import BaseModel, Field


class FieldUpdate(BaseModel):
    field_id: str = Field(description="The id of a field on the form, exactly as listed")
    value: str = Field(
        description=(
            "The value as it should be written on an English form: names and places in Roman letters, "
            "dates as DD/MM/YYYY, numbers as digits, choices exactly as listed. "
            "Copy placeholders such as [AADHAAR_1] or [MOBILE_1] exactly."
        )
    )
    spoken_back: str = Field(
        description="How to say this value back to the person, in their language and script, e.g. 'रमेश कुमार'"
    )
    heard_as: str = Field(description="The words in the person's message that this value comes from")
    confidence: Literal["high", "medium", "low"]


class FormTurn(BaseModel):
    updates: List[FieldUpdate] = Field(description="Fields to fill or correct from this message only")
    reply: str = Field(
        description=(
            "What to say to the person next, in their language: one or two short, warm sentences. "
            "Briefly confirm what you understood and ask for the next one or two missing fields."
        )
    )
    asking_for: List[str] = Field(description="Ids of the fields the reply asks for")
    unclear: List[str] = Field(description="Anything in the message you could not understand or place, in English")
    wants_to_review: bool = Field(
        description="True if the person asked to hear the form, said they are finished, or every required field is filled"
    )


class ReadbackLines(BaseModel):
    lines: List[str] = Field(description="One short line per filled field, 'label: value', in the person's language")
    closing_question: str = Field(description="Ask, in the person's language, whether everything is correct")
