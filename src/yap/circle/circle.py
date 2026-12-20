from __future__ import annotations

import random
import threading
from collections import deque
from collections.abc import Callable, Generator, Iterator
from typing import Any, Literal, TypeVar

from yap.circle.dialogue import BROADCAST, Message, Reply, render_transcript
from yap.circle.events import (
    CharacterAction,
    ConversationEvent,
    Ended,
    EndReason,
    Joined,
    Left,
    Silence,
    Spoke,
    Thinking,
)
from yap.hooks.events import (
    CircleEvent,
    ConversationEnded,
    ConversationStarted,
    LinesForgotten,
    MemberJoined,
    MemberLeft,
    MemberSpoke,
    PromptBuilding,
)
from yap.hooks.registry import HookProvider, HookRegistry
from yap.person import Person

E = TypeVar("E", bound=CircleEvent)

Transition = Literal["join", "leave"]


def _name_of(person: Person | str) -> str:
    return person if isinstance(person, str) else person.name


class Circle:
    def __init__(
        self,
        members: list[Person] | None = None,
        *,
        vibe: str | None = None,
        root: Person | None = None,
        context_turns: int = 10,
        max_lulls: int = 2,
        seed: int | None = None,
        hooks: list[HookProvider | Callable[[Any], None]] | None = None,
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
        # Keep every speaker in the transcript window.
        self._context_turns = max(context_turns, len(members))
        self._by_name: dict[str, Person] = {p.name: p for p in members}
        # Silences in a row (nobody picks up the last line) before the talk dies.
        self._max_lulls = max_lulls
        self._lock = threading.Lock()
        self._pending: list[tuple[Person, Transition]] = []
        self._stop = threading.Event()
        self._running = False
        self._end_reason: EndReason | None = None
        # Decides who jumps in uninvited; seed it for reproducible runs.
        self._rng = random.Random(seed)
        self._hooks = HookRegistry()
        for hook in hooks or []:
            self.add_hook(hook)

    # --- public ---------------------------------------------------------------

    def converse(self, prompt: str, *, max_turns: int = -1) -> Iterator[ConversationEvent]:
        # Nothing runs (or is checked) until the first next().
        return self._converse(prompt, max_turns)

    def stop(self) -> None:
        # Safe from any thread. The running conversation ends after the
        # current turn; replies still in flight finish but aren't yielded.
        # If none is running yet, the next one ends before its first turn.
        self._stop.set()

    def is_running(self) -> bool:
        with self._lock:
            return self._running

    def get_end_reason(self) -> EndReason | None:
        # Why the last conversation ended; None before the first one ends.
        with self._lock:
            return self._end_reason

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
        name = _name_of(person)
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

    def add_hook(
        self,
        hook: HookProvider | Callable[[Any], None],
        event_type: type[CircleEvent] | None = None,
    ) -> None:
        if isinstance(hook, HookProvider):
            hook.register(self._hooks)
        else:
            self._hooks.add(hook, event_type)

    def get_members(self) -> list[Person]:
        with self._lock:
            return list(self._members)

    def get_member(self, name: str) -> Person | None:
        with self._lock:
            return self._by_name.get(name)

    def has_member(self, person: Person | str) -> bool:
        name = _name_of(person)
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
            name = _name_of(person)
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
        return isinstance(person, (str, Person)) and self.has_member(person)

    # --- private --------------------------------------------------------------

    def _converse(self, prompt: str, max_turns: int) -> Iterator[ConversationEvent]:
        with self._lock:
            # Checked and set here, when iteration starts, so a generator that is
            # never iterated can't leave the circle marked as running.
            if self._running:
                raise RuntimeError("a conversation is already running in this circle")
            self._settle_pending()
            if len(self._members) < 2:
                raise ValueError(
                    f"converse() needs at least 2 members, circle has {len(self._members)}"
                )
            opener = self._effective_root()
            self._running = True
            self._end_reason = None
        reason: EndReason = "error"
        try:
            reason = yield from self._turns(prompt, opener, max_turns)
        except GeneratorExit:
            # The caller stopped iterating (break, close, garbage collected).
            reason = "closed"
            raise
        finally:
            with self._lock:
                self._running = False
                self._end_reason = reason
                self._stop.clear()

    def _turns(
        self, prompt: str, opener: Person, max_turns: int
    ) -> Generator[ConversationEvent, None, EndReason]:
        # One speaker per turn; each hears everything said before them.
        recent: deque[Message] = deque()
        last = Message(speaker=None, content=prompt, recipients=[opener.name])
        self._emit(self._event(ConversationStarted, prompt, recent))
        turn = 0
        lulls = 0

        def why_end() -> EndReason | None:
            if self._stop.is_set():
                return "stopped"
            if max_turns >= 0 and turn >= max_turns:
                return "max_turns"
            if len(self._members) < 2:
                return "too_few"
            return None

        while (reason := why_end()) is None:
            with self._lock:
                # Joins and leaves wait until the opener has put the topic out.
                opened = last.speaker is not None
                transition = (
                    t if opened and self._pending
                    and (t := self._pending.pop(0))[0] in self._members
                    else None
                )

            if transition:
                speaker, kind = transition
                if kind == "join":
                    yield Joined(character=speaker.name, character_id=speaker.id)
            else:
                speaker = self._next_speaker(last, lull=lulls > 0)
                if speaker is None:
                    # Nobody picked it up: silence. Enough of those and it's over.
                    lulls += 1
                    if lulls > self._max_lulls:
                        reason = "lull"
                        break
                    yield Silence()
                    continue

            yield Thinking(character=speaker.name, character_id=speaker.id)
            reply = None
            if not self._stop.is_set():
                if transition:
                    reply = self._prompt_transition(speaker, transition[1], prompt, recent)
                else:
                    reply = self._prompt_speaker(speaker, last, prompt, recent, lull=lulls > 0)

            if reply is None or self._stop.is_set():
                # Stopped while this reply was in flight: drop it.
                if transition:
                    self._requeue(transition)
                reason = "stopped"
                break

            last = Message(
                speaker=speaker.name,
                content=reply.content,
                recipients=reply.recipients,
            )
            recent.append(last)
            self._forget_overflow(prompt, recent)
            self._emit(self._event(MemberSpoke, prompt, recent, speaker=speaker, message=last))
            if transition and transition[1] == "join":
                self._emit(self._event(MemberJoined, prompt, recent, person=speaker))
            yield Spoke(
                character_id=speaker.id,
                message=last,
                action=self._action(speaker, reply, arriving_or_leaving=bool(transition)),
            )
            turn += 1
            lulls = 0
            if transition and transition[1] == "leave":
                with self._lock:
                    self._drop(speaker)
                self._emit(self._event(MemberLeft, prompt, recent, person=speaker))
                yield Left(character=speaker.name, character_id=speaker.id)
        self._emit(self._event(ConversationEnded, prompt, recent, reason=reason))
        yield Ended(reason=reason)
        return reason

    def _action(
        self, speaker: Person, reply: Reply, *, arriving_or_leaving: bool
    ) -> CharacterAction | None:
        gesture = reply.gesture or ("wave" if arriving_or_leaving else None)
        if gesture is None:
            return None
        return CharacterAction(character=speaker.name, character_id=speaker.id, action=gesture)

    def _forget_overflow(self, topic: str, recent: deque[Message]) -> None:
        with self._lock:
            window = self._context_turns
        forgotten = [recent.popleft() for _ in range(len(recent) - window)]
        if forgotten:
            self._emit(self._event(LinesForgotten, topic, recent, lines=tuple(forgotten)))

    def _event(self, kind: type[E], topic: str, recent: deque[Message], **fields: Any) -> E:
        # Every event carries the same snapshot, plus its own fields.
        with self._lock:
            members = tuple(self._members)
        return kind(circle=self, topic=topic, members=members, recent=tuple(recent), **fields)

    def _emit(self, event: CircleEvent) -> None:
        self._hooks.emit(event)

    def _requeue(self, unspoken: tuple[Person, Transition]) -> None:
        # A join/leave that never got its turn stays pending, ahead of newer ones.
        with self._lock:
            self._pending.insert(0, unspoken)

    def _next_speaker(self, msg: Message, *, lull: bool = False) -> Person | None:
        with self._lock:
            members = list(self._members)
        if lull:
            # Anyone may break the silence, including whoever spoke last.
            return self._pick_responsive(members)
        others = [p for p in members if p.name != msg.speaker]
        if not others:
            return None
        if msg.speaker is None:
            # The opening prompt: the opener always opens, nobody jumps in.
            addressed = [p for p in others if p.name in msg.recipients]
            return addressed[0] if addressed else self._rng.choice(others)
        if BROADCAST in msg.recipients:
            return self._pick_responsive(others)
        addressed = [p for p in others if p.name in msg.recipients]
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
        topic: str,
        recent: deque[Message],
        *,
        lull: bool = False,
    ) -> Reply:
        header = self._build_header(speaker, topic, recent)
        if lull:
            instruction = (
                f"{header}\n\n"
                f"{render_transcript(recent)}\n\n"
                f"Nobody picked up on that last line; there's a pause in the conversation. "
                f"Break the silence: pick the thread back up or move things along."
            )
        elif msg.speaker is None:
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
                f"{render_transcript(recent)}\n\n"
                f"{addressed}\n\n"
                f"It is your turn. Respond in character."
            )

        # Last, so it's the freshest instruction and wins over a general vibe.
        if notes := speaker.personality_notes():
            instruction += f"\n\n{notes}"
        return speaker.utter(instruction, Reply)

    def _prompt_transition(
        self, speaker: Person, kind: Transition, topic: str, recent: deque[Message]
    ) -> Reply:
        header = self._build_header(speaker, topic, recent)
        transcript = (
            render_transcript(recent) if recent else "(Nobody has said anything yet.)"
        )
        if kind == "join":
            cue = (
                "You just walked up and joined this group. Introduce yourself quickly "
                "and jump into what they're talking about."
            )
        else:
            cue = (
                "You have to head out now. Say a quick goodbye in character. "
                "Don't start anything new."
            )
        instruction = f"{header}\n\n{transcript}\n\n{cue}"
        # Length comes from the personality, same as a regular turn.
        if notes := speaker.personality_notes():
            instruction += f"\n\n{notes}"
        return speaker.utter(instruction, Reply)

    def _build_header(self, speaker: Person, topic: str, recent: deque[Message]) -> str:
        # Read a snapshot: members may change while a prompt is being built.
        with self._lock:
            vibe = self._vibe
        prompting = self._event(PromptBuilding, topic, recent, speaker=speaker)
        members = prompting.members
        parts = []
        if vibe:
            parts.append(vibe)
        lines = ["Members present:"]
        for p in members:
            desc = f" — {p.public_description}" if p.public_description else ""
            you = " (you)" if p is speaker else ""
            lines.append(f"- {p.name}{you}{desc}")
        parts.append("\n".join(lines))
        # Same snapshot as the list above, so hooks see who's listed.
        self._emit(prompting)
        parts.extend(prompting.sections)
        return "\n\n".join(parts)
