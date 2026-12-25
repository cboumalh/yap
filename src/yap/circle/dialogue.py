from __future__ import annotations

from collections.abc import Iterable
from typing import Literal

from pydantic import BaseModel, Field

BROADCAST = "*"

Transition = Literal["join", "leave"]


class Message(BaseModel):
    speaker: str | None = None  # None for the opening prompt
    content: str
    recipients: list[str] = Field(default_factory=lambda: [BROADCAST])


Gesture = Literal["laugh", "cry", "angry", "surprised", "wave", "nod", "shrug"]


class Reply(BaseModel):
    content: str = Field(..., description="What you say, in character.")
    recipients: list[str] = Field(
        default_factory=lambda: [BROADCAST],
        description=(
            "Names of members you are addressing, or ['*'] to address everyone. "
            "Use names exactly as given."
        ),
    )
    gesture: Gesture | None = Field(
        default=None,
        description=(
            "A gesture to go with the line, only when it fits naturally. "
            "Leave it empty most of the time."
        ),
    )
    leaving: bool = Field(
        default=False,
        description=(
            "True only if you're heading out of the conversation now, and this line "
            "is your goodbye. Leave it false otherwise."
        ),
    )
    new_topic: str | None = Field(
        default=None,
        description=(
            "Only when this line deliberately steers the group onto a different "
            "subject: that subject, in a few words. Leave it empty while you're "
            "still on the current topic, new angles on it included."
        ),
    )


def render_transcript(messages: Iterable[Message]) -> str:
    lines = []
    for m in messages:
        target = "everyone" if BROADCAST in m.recipients else ", ".join(m.recipients)
        speaker = m.speaker or "(prompt)"
        lines.append(f"{speaker} → {target}: {m.content}")
    return "\n".join(lines)
