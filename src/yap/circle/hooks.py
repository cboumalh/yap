from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from yap.circle.dialogue import Message
from yap.circle.events import EndReason
from yap.person import Person

if TYPE_CHECKING:
    from yap.circle.circle import Circle  # circle.py imports this module


@dataclass(frozen=True)
class CircleEvent:
    circle: Circle
    topic: str
    members: tuple[Person, ...]


@dataclass(frozen=True)
class ConversationStarted(CircleEvent):
    pass


@dataclass(frozen=True)
class MemberSpoke(CircleEvent):
    speaker: Person
    message: Message
    recent: tuple[Message, ...]


@dataclass(frozen=True)
class MemberJoined(CircleEvent):
    person: Person
    recent: tuple[Message, ...]


@dataclass(frozen=True)
class MemberLeft(CircleEvent):
    person: Person
    recent: tuple[Message, ...]


@dataclass(frozen=True)
class TopicChanged(CircleEvent):
    by: Person | None = None


@dataclass(frozen=True)
class LinesForgotten(CircleEvent):
    lines: tuple[Message, ...]


@dataclass(frozen=True)
class ConversationEnded(CircleEvent):
    reason: EndReason
    recent: tuple[Message, ...]


@dataclass(frozen=True)
class PromptBuilding(CircleEvent):
    speaker: Person
    recent: tuple[Message, ...]
    sections: list[str] = field(default_factory=list)
