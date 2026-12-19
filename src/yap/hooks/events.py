from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from yap.circle.circle import Circle, EndReason
    from yap.circle.message import Message
    from yap.person import Person


@dataclass(frozen=True)
class Event:
    circle: Circle
    topic: str
    members: tuple[Person, ...]
    recent: tuple[Message, ...]


@dataclass(frozen=True)
class Started(Event):
    pass


@dataclass(frozen=True)
class Said(Event):
    speaker: Person
    message: Message


@dataclass(frozen=True)
class Joined(Event):
    person: Person


@dataclass(frozen=True)
class Left(Event):
    person: Person


@dataclass(frozen=True)
class Forgot(Event):
    lines: tuple[Message, ...]


@dataclass(frozen=True)
class Ended(Event):
    reason: EndReason


@dataclass(frozen=True)
class Prompting(Event):
    speaker: Person
    sections: list[str] = field(default_factory=list)
