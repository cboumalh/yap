from __future__ import annotations

import random
import threading
from collections import deque
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Literal, TypeVar

from pydantic import BaseModel, Field

from yap.person import Person

BROADCAST = "*"

Transition = Literal["join", "leave"]
R = TypeVar("R")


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


class Circle:
    def __init__(
        self,
        members: list[Person] | None = None,
        *,
        vibe: str | None = None,
        root: Person | None = None,
        max_pending: int = 32,
        context_turns: int = 10,
        seed: int | None = None,
    ) -> None:
        members = list(members or [])
        if root is not None and root not in members:
            raise ValueError("root must be one of members")
        names = [p.name for p in members]
        if len(set(names)) != len(names):
            raise ValueError("members must have unique names")

        self._members = members
        self._vibe = vibe
        self._root = root
        self.max_pending = max_pending
        # Keep every speaker in the transcript window.
        self._context_turns = max(context_turns, len(members))
        self._by_name: dict[str, Person] = {p.name: p for p in members}
        self._lock = threading.Lock()
        self._pending: list[tuple[Person, Transition]] = []
        self._stop = threading.Event()
        # Decides who jumps in uninvited; seed it for reproducible runs.
        self._rng = random.Random(seed)

    # --- public ---------------------------------------------------------------

    def converse(self, prompt: str, *, max_turns: int = -1) -> Iterator[Message]:
        with self._lock:
            self._settle_pending()
            if len(self._members) < 2:
                raise ValueError(
                    f"converse() needs at least 2 members, circle has {len(self._members)}"
                )
            opener = self._effective_root()
        self._stop.clear()
        return self._converse(prompt, opener, max_turns)

    def stop(self) -> None:
        # Safe from any thread. The running conversation ends after the
        # current turn; replies still in flight finish but aren't yielded.
        self._stop.set()

    def add(self, person: Person) -> None:
        with self._lock:
            if person.name in self._by_name:
                raise ValueError(f"{person.name!r} is already in the circle")
            # Keep every speaker in the transcript window.
            self._context_turns = max(self._context_turns, len(self._members) + 1)
            self._members.append(person)
            self._by_name[person.name] = person
            self._pending.append((person, "join"))

    def remove(self, person: Person | str) -> None:
        name = person if isinstance(person, str) else person.name
        with self._lock:
            member = self._by_name.get(name)
            if member is None:
                raise KeyError(f"{name!r} is not in the circle")
            if (member, "join") in self._pending:
                # Never got to speak: leave quietly.
                self._pending.remove((member, "join"))
                self._drop(member)
                return
            if (member, "leave") not in self._pending:
                self._pending.append((member, "leave"))

    def get_members(self) -> list[Person]:
        with self._lock:
            return list(self._members)

    def get_member(self, name: str) -> Person | None:
        with self._lock:
            return self._by_name.get(name)

    def has_member(self, person: Person | str) -> bool:
        name = person if isinstance(person, str) else person.name
        with self._lock:
            return name in self._by_name

    def get_root(self) -> Person | None:
        with self._lock:
            return self._effective_root()

    def set_root(self, person: Person | str | None) -> None:
        with self._lock:
            if person is None:
                self._root = None
                return
            name = person if isinstance(person, str) else person.name
            member = self._by_name.get(name)
            if member is None:
                raise KeyError(f"{name!r} is not in the circle")
            self._root = member

    def get_vibe(self) -> str | None:
        return self._vibe

    def set_vibe(self, vibe: str | None) -> None:
        with self._lock:
            self._vibe = vibe

    def get_context_turns(self) -> int:
        return self._context_turns

    def __len__(self) -> int:
        return len(self._members)

    def __contains__(self, person: object) -> bool:
        name = person if isinstance(person, str) else getattr(person, "name", None)
        return isinstance(name, str) and self.has_member(name)

    # --- private --------------------------------------------------------------

    def _converse(self, prompt: str, opener: Person, max_turns: int) -> Iterator[Message]:
        recent: deque[Message] = deque(maxlen=self._context_turns)
        queue: deque[Message] = deque()
        queue.append(Message(speaker=None, content=prompt, recipients=[opener.name]))

        turn = 0

        def keep_going() -> bool:
            has_work = bool(queue or self._pending)
            has_budget = max_turns < 0 or turn < max_turns
            return has_work and has_budget and not self._stop.is_set()

        while keep_going():
            with self._lock:
                transitions, self._pending = self._pending, []
                if recent.maxlen != self._context_turns:
                    recent = deque(recent, maxlen=self._context_turns)

            if transitions:
                people = [p for p, _ in transitions]
                replies = self._fan_out(
                    transitions, lambda t: self._prompt_transition(t[0], t[1], recent)
                )
                kinds = {p.name: k for p, k in transitions}
            else:
                msg = queue.popleft()
                people = self._resolve_recipients(msg)
                if not people:
                    continue
                replies = self._fan_out(
                    people, lambda p: self._prompt_speaker(p, msg, recent)
                )
                kinds = {}

            for i, (speaker, reply) in enumerate(zip(people, replies)):
                if self._stop.is_set():
                    # Stopped while replies were in flight: drop the rest.
                    self._requeue(transitions[i:])
                    break
                stamped = Message(
                    speaker=speaker.name,
                    content=reply.content,
                    recipients=reply.recipients,
                )
                recent.append(stamped)
                yield stamped
                turn += 1
                if kinds.get(speaker.name) == "leave":
                    with self._lock:
                        self._drop(speaker)
                if max_turns >= 0 and turn >= max_turns:
                    self._requeue(transitions[i + 1:])
                    break
                if stamped.recipients and len(queue) < self.max_pending:
                    queue.append(stamped)

    def _requeue(self, unspoken: list[tuple[Person, Transition]]) -> None:
        # Joins/leaves that never got their turn stay pending, ahead of newer ones.
        if unspoken:
            with self._lock:
                self._pending[:0] = unspoken

    def _resolve_recipients(self, msg: Message) -> list[Person]:
        names = msg.recipients
        with self._lock:
            candidates = [p for p in self._members if p.name != msg.speaker]
        if BROADCAST in names:
            return candidates
        addressed = [p for p in candidates if p.name in names]
        if msg.speaker is None:
            # The opening prompt comes from outside the circle: nobody jumps in.
            return addressed
        # Each person says how much they want in; the circle rolls the dice.
        interrupters = [
            p for p in candidates
            if p.name not in names and self._rng.random() < p.interrupt_urge()
        ]
        return addressed + interrupters

    def _drop(self, person: Person) -> None:
        # Caller holds self._lock.
        if self._by_name.pop(person.name, None) is not None:
            self._members.remove(person)

    def _settle_pending(self) -> None:
        # Caller holds self._lock.
        pending, self._pending = self._pending, []
        for person, kind in pending:
            if kind == "leave":
                self._drop(person)

    def _effective_root(self) -> Person | None:
        # Caller holds self._lock.
        if self._root in self._members:
            return self._root
        return self._members[0] if self._members else None

    def _prompt_speaker(
        self,
        speaker: Person,
        msg: Message,
        recent: deque[Message],
    ) -> Message:
        header = self._build_header()
        if not recent:
            instruction = (
                f"{header}\n\n"
                f"You are opening a conversation on this topic:\n\n"
                f"{msg.content}\n\n"
                f"Speak to everyone."
            )
        else:
            if BROADCAST in msg.recipients:
                addressed = "The message you are responding to was addressed to everyone."
            elif speaker.name in msg.recipients:
                addressed = "The message you are responding to was addressed to you specifically."
            else:
                addressed = (
                    f"You are overhearing a message addressed to "
                    f"{', '.join(msg.recipients)}."
                )
            instruction = (
                f"{header}\n\n"
                f"{self._render_transcript(recent)}\n\n"
                f"{addressed}\n\n"
                f"It is your turn. Respond in character."
            )

        return speaker.utter(instruction, Message)

    def _prompt_transition(
        self, speaker: Person, kind: Transition, recent: deque[Message]
    ) -> Message:
        header = self._build_header()
        transcript = (
            self._render_transcript(recent) if recent else "(Nobody has said anything yet.)"
        )
        if kind == "join":
            cue = (
                "You just walked up and joined this group. Introduce yourself quickly — "
                "a line, maybe two — and jump into what they're talking about."
            )
        else:
            cue = (
                "You have to head out now. Say a quick goodbye in character. "
                "Don't start anything new."
            )
        return speaker.utter(f"{header}\n\n{transcript}\n\n{cue}", Message)

    def _build_header(self) -> str:
        # Runs on worker threads while members may change: read a snapshot.
        with self._lock:
            vibe, members = self._vibe, list(self._members)
        parts = []
        if vibe:
            parts.append(vibe)
        lines = ["Members present:"]
        for p in members:
            desc = f" — {p.public_description}" if p.public_description else ""
            lines.append(f"- {p.name}{desc}")
        parts.append("\n".join(lines))
        return "\n\n".join(parts)

    def _render_transcript(self, recent: deque[Message]) -> str:
        lines = []
        for m in recent:
            target = "everyone" if BROADCAST in m.recipients else ", ".join(m.recipients)
            speaker = m.speaker or "(prompt)"
            lines.append(f"{speaker} → {target}: {m.content}")
        return "\n".join(lines)

    # --- helpers --------------------------------------------------------------

    @staticmethod
    def _fan_out(items: list, fn: Callable[..., R], max_parallel: int = 8) -> list[R]:
        with ThreadPoolExecutor(max_workers=min(len(items), max_parallel)) as pool:
            return list(pool.map(fn, items))
