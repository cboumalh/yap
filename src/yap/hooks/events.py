from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from yap.circle.circle import Circle
    from yap.circle.events import EndReason
    from yap.circle.dialogue import Message
    from yap.person import Person


@dataclass(frozen=True)
class CircleEvent:
    circle: Circle
    topic: str
    members: tuple[Person, ...]
    recent: tuple[Message, ...]


@dataclass(frozen=True)
class ConversationStarted(CircleEvent):
    pass


@dataclass(frozen=True)
class MemberSpoke(CircleEvent):
    speaker: Person
    message: Message


@dataclass(frozen=True)
class MemberJoined(CircleEvent):
    person: Person


@dataclass(frozen=True)
class MemberLeft(CircleEvent):
    person: Person


@dataclass(frozen=True)
class LinesForgotten(CircleEvent):
    lines: tuple[Message, ...]


@dataclass(frozen=True)
class ConversationEnded(CircleEvent):
    reason: EndReason


@dataclass(frozen=True)
class PromptBuilding(CircleEvent):
    speaker: Person
    sections: list[str] = field(default_factory=list)
