from __future__ import annotations

from collections.abc import Iterable

from pydantic import BaseModel, Field

BROADCAST = "*"


class Message(BaseModel):
    speaker: str | None = Field(
        default=None,
        description="Name of the speaker. None for the initial prompt.",
    )
    content: str = Field(..., description="What you want to say, in character.")
    recipients: list[str] = Field(
        default_factory=lambda: [BROADCAST],
        description=(
            "Names of members you are addressing, or ['*'] to address everyone. "
            "Use names exactly as given."
        ),
    )


def render_transcript(messages: Iterable[Message]) -> str:
    lines = []
    for m in messages:
        target = "everyone" if BROADCAST in m.recipients else ", ".join(m.recipients)
        speaker = m.speaker or "(prompt)"
        lines.append(f"{speaker} → {target}: {m.content}")
    return "\n".join(lines)
