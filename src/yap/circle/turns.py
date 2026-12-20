from __future__ import annotations

import random
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from yap.circle.dialogue import BROADCAST, Message

if TYPE_CHECKING:
    from yap.person import Person


@runtime_checkable
class TurnPolicy(Protocol):
    def next_speaker(
        self, members: list[Person], last: Message, *, lull: bool
    ) -> Person | None:
        """Who speaks next, given everyone present and the last line, or None for
        a silence. `lull` is true when the last turn was already a silence."""
        ...


class NaturalTurns:
    # Whoever's addressed answers, if they feel like it (respond_urge); anyone
    # else may cut in on a line meant for someone else (interrupt_urge).

    def __init__(self, seed: int | None = None) -> None:
        self._rng = random.Random(seed)

    def next_speaker(
        self, members: list[Person], last: Message, *, lull: bool
    ) -> Person | None:
        if lull:
            # Anyone may break the silence, including whoever spoke last.
            return self._pick_responsive(members)
        others = [p for p in members if p.name != last.speaker]
        if not others:
            return None
        if last.speaker is None:
            # The opening prompt: the opener always opens, nobody jumps in.
            addressed = [p for p in others if p.name in last.recipients]
            return addressed[0] if addressed else self._rng.choice(others)
        if BROADCAST in last.recipients:
            return self._pick_responsive(others)
        addressed = [p for p in others if p.name in last.recipients]
        interrupters = [
            p for p in others
            if p not in addressed and self._rng.random() < p.interrupt_urge()
        ]
        if interrupters:
            return self._rng.choice(interrupters)
        if addressed:
            return self._pick_responsive(addressed)
        # Nobody addressed is here anymore: someone fills the silence.
        return self._rng.choice(others)

    def _pick_responsive(self, candidates: list[Person]) -> Person | None:
        willing = [p for p in candidates if self._rng.random() < p.respond_urge()]
        return self._rng.choice(willing) if willing else None
