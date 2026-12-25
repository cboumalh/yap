from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from yap.circle.dialogue import Gesture, Message

EndReason = Literal["max_turns", "stopped", "lull", "too_few", "closed", "error"]


class Thinking(BaseModel):
    type: Literal["thinking"] = "thinking"
    person: str
    person_id: str


class Spoke(BaseModel):
    type: Literal["spoke"] = "spoke"
    person_id: str
    message: Message
    gesture: Gesture | None = None


class Joined(BaseModel):
    type: Literal["joined"] = "joined"
    person: str
    person_id: str


class Left(BaseModel):
    type: Literal["left"] = "left"
    person: str
    person_id: str


class NewTopic(BaseModel):
    type: Literal["topic"] = "topic"
    topic: str
    person: str | None = None
    person_id: str | None = None


class Silence(BaseModel):
    type: Literal["silence"] = "silence"


class Ended(BaseModel):
    type: Literal["ended"] = "ended"
    reason: EndReason


ConversationEvent = Annotated[
    Thinking | Spoke | Joined | Left | NewTopic | Silence | Ended,
    Field(discriminator="type"),
]
