from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from yap.circle.dialogue import Gesture, Message

EndReason = Literal["max_turns", "stopped", "lull", "too_few", "closed", "error"]


class CharacterAction(BaseModel):
    character: str
    character_id: str
    action: Gesture


class Thinking(BaseModel):
    type: Literal["thinking"] = "thinking"
    character: str
    character_id: str


class Spoke(BaseModel):
    type: Literal["spoke"] = "spoke"
    character_id: str
    message: Message
    action: CharacterAction | None = None


class Joined(BaseModel):
    type: Literal["joined"] = "joined"
    character: str
    character_id: str


class Left(BaseModel):
    type: Literal["left"] = "left"
    character: str
    character_id: str


class Silence(BaseModel):
    type: Literal["silence"] = "silence"


class Ended(BaseModel):
    type: Literal["ended"] = "ended"
    reason: EndReason


ConversationEvent = Annotated[
    Thinking | Spoke | Joined | Left | Silence | Ended,
    Field(discriminator="type"),
]
