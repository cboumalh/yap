"""One circle: a group of people talking about a topic."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from yap import Circle, Person, Recap, Relationships, load_people

from .base import PEOPLE, Event, Query, card, fake_voice, number

CIRCLE_ID = "main"


class CircleFormat:
    name = "circle"
    title = "Circle"

    def open(self, query: Query, *, fake: bool) -> CircleSession:
        wanted = [w for w in query.get("people", "").split(",") if w]
        topic = query.get("topic", "").strip() or "Who's the GOAT in soccer?"
        vibe = query.get("vibe", "").strip() or None
        turns = number(query, "turns", default=20, low=1, high=500)
        try:
            people = list(load_people(PEOPLE, wanted).values())
        except KeyError as error:
            raise ValueError(f"unknown person: {error.args[0]}") from None
        if len(people) < 2:
            raise ValueError("pick at least two people")

        hooks: list[Any] = [Relationships()] if fake else [Relationships(), Recap()]
        circle = Circle(members=people, vibe=vibe, hooks=hooks)
        if fake:
            for person in people:
                fake_voice(person, lambda p=person: [m.name for m in circle.get_members() if m.id != p.id])
        return CircleSession(circle, people, topic, vibe, turns)


class CircleSession:
    def __init__(self, circle: Circle, people: list[Person], topic: str, vibe: str | None, turns: int) -> None:
        self._circle = circle
        self._people = people
        self._topic = topic
        self._vibe = vibe
        self._turns = turns
        self._stream: Iterator[Any] | None = None

    def events(self) -> Iterator[Event]:
        yield {
            "type": "scene",
            "format": CircleFormat.name,
            "circles": [{
                "id": CIRCLE_ID,
                "topic": self._topic,
                "vibe": self._vibe or "",
                "turns": self._turns,
                "people": [card(p) for p in self._people],
            }],
        }
        self._stream = self._circle.converse(self._topic, max_turns=self._turns)
        for event in self._stream:
            yield {**event.model_dump(), "circle": CIRCLE_ID}

    def close(self) -> None:
        if self._stream is not None:
            self._stream.close()  # type: ignore[attr-defined]
