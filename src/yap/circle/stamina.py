from __future__ import annotations

import random

from yap.circle.hooks import (
    ConversationStarted,
    MemberJoined,
    MemberLeft,
    MemberSpoke,
    PromptBuilding,
)
from yap.hooks.registry import HookRegistry

TIRED_NOTE = (
    "You've been in this conversation a while and you're running out of steam. "
    "When it feels natural, wrap up: say your goodbye and head out."
)


class Stamina:
    def __init__(self, *, grace: int = 3, endurance: int = 10, seed: int | None = None) -> None:
        self._grace = max(0, grace)
        self._endurance = max(1, endurance)
        self._rng = random.Random(seed)
        self._present: dict[str, int] = {}
        self._tired: set[str] = set()

    def register(self, hooks: HookRegistry) -> None:
        hooks.add(self._start)
        hooks.add(self._arrive)
        hooks.add(self._depart)
        hooks.add(self._tick)
        hooks.add(self._add_notes)

    def is_tired(self, person_id: str) -> bool:
        return person_id in self._tired

    def _start(self, event: ConversationStarted) -> None:
        self._present.clear()
        self._tired.clear()

    def _arrive(self, event: MemberJoined) -> None:
        self._present[event.person.id] = 0

    def _depart(self, event: MemberLeft) -> None:
        # Coming back later starts fresh.
        self._present.pop(event.person.id, None)
        self._tired.discard(event.person.id)

    def _tick(self, event: MemberSpoke) -> None:
        for p in event.members:
            turns = self._present[p.id] = self._present.get(p.id, 0) + 1
            if p.id in self._tired or turns <= self._grace:
                continue
            if self._rng.random() < (1 - p.stamina()) / self._endurance:
                self._tired.add(p.id)

    def _add_notes(self, event: PromptBuilding) -> None:
        if event.speaker.id in self._tired:
            event.sections.append(TIRED_NOTE)
