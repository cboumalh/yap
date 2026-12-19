from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING

from yap.hooks.events import Ended, Event, Left, Prompting
from yap.hooks.registry import HookRegistry
from yap.circle.message import render_transcript

if TYPE_CHECKING:
    from yap.hooks.scribe import Scribe
    from yap.person import Person

log = logging.getLogger(__name__)


class Memories:
    """Each person writes a memory when they leave or the conversation ends, and
    carries their latest few into every prompt, in this circle or any other.

    One model call per person per conversation, plus one per departure. Give it
    the circle's Scribe so a memory covers the whole conversation, not just the
    lines still in the transcript window.
    """

    def __init__(self, *, scribe: Scribe | None = None, limit: int = 3) -> None:
        self._scribe = scribe
        self._limit = limit

    def register(self, hooks: HookRegistry) -> None:
        hooks.add(self._on_leave)
        hooks.add(self._on_end)
        hooks.add(self._add_notes)

    def _on_leave(self, event: Left) -> None:
        self._reflect(event, event.person)

    def _on_end(self, event: Ended) -> None:
        if len(event.members) == 1:
            self._reflect(event, event.members[0])
            return
        # Independent calls, one per person: run them side by side.
        with ThreadPoolExecutor(max_workers=max(1, len(event.members))) as pool:
            for p in event.members:
                pool.submit(self._reflect, event, p)

    def _add_notes(self, event: Prompting) -> None:
        if notes := event.speaker.memory_notes(self._limit):
            event.sections.append(notes)

    def _reflect(self, event: Event, person: Person) -> None:
        if not event.recent:
            return
        people = tuple(dict.fromkeys(
            m.speaker for m in event.recent if m.speaker and m.speaker != person.name
        ))
        try:
            person.reflect(
                event.topic,
                render_transcript(event.recent),
                earlier=self._scribe.recap() if self._scribe else None,
                people=people,
            )
        except Exception:
            # Pool threads would swallow it silently; say so instead.
            log.warning("couldn't write a memory for %s", person.name, exc_info=True)
