from __future__ import annotations

import threading
from collections import deque
from collections.abc import Callable, Generator, Iterator
from typing import Any, TypeVar

from yap.circle.dialogue import Message, Reply, Transition
from yap.circle.events import (
    ConversationEvent,
    Ended,
    EndReason,
    Joined,
    Left,
    NewTopic,
    Silence,
    Spoke,
    Thinking,
)
from yap.circle.prompts import DefaultPrompts, Prompts, Scene
from yap.circle.stamina import Stamina
from yap.circle.turns import NaturalTurns, TurnPolicy
from yap.circle.hooks import (
    CircleEvent,
    ConversationEnded,
    ConversationStarted,
    LinesForgotten,
    MemberJoined,
    MemberLeft,
    MemberSpoke,
    PromptBuilding,
    TopicChanged,
)
from yap.hooks.registry import HookProvider, HookRegistry
from yap.person import Person

E = TypeVar("E", bound=CircleEvent)


def _name_of(who: Person | str) -> str:
    return who if isinstance(who, str) else who.name


class Circle:
    def __init__(
        self,
        members: list[Person] | None = None,
        *,
        vibe: str | None = None,
        root: Person | None = None,
        context_turns: int = 50,
        max_lulls: int | None = None,
        turns: TurnPolicy | None = None,
        prompts: Prompts | None = None,
        stamina: Stamina | None = None,
        hooks: list[HookProvider | Callable[[Any], None]] | None = None,
    ) -> None:
        members = list(members or [])
        if root is not None and root not in members:
            raise ValueError("root must be one of members")
        names = [p.name for p in members]
        if len(set(names)) != len(names):
            raise ValueError("members must have unique names")
        ids = [p.id for p in members]
        if len(set(ids)) != len(ids):
            raise ValueError("members must have unique ids")

        self._members = members
        self._vibe = vibe
        self._root = root
        # Keep every speaker in the transcript window.
        self._context_turns = max(context_turns, len(members))
        # Silences in a row (nobody picks up the last line) before the talk dies.
        # None means it never dies of silence.
        self._max_lulls = max_lulls
        self._lock = threading.Lock()
        self._pending: list[tuple[Person, Transition]] = []
        self._stop = threading.Event()
        self._running = False
        self._end_reason: EndReason | None = None
        self._topic: str | None = None
        self._topic_changed = False
        self._topic_by: Person | None = None
        self._turn_policy = turns if turns is not None else NaturalTurns()
        self._prompts = prompts if prompts is not None else DefaultPrompts()
        self._hooks = HookRegistry()
        if stamina is not None:
            self.add_hook(stamina)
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

    def get_topic(self) -> str | None:
        # What the running (or last) conversation is about; None before the first one.
        with self._lock:
            return self._topic

    def set_topic(self, topic: str) -> None:
        topic = topic.strip()
        if not topic:
            raise ValueError("topic can't be empty")
        self._change_topic(topic, by=None)

    def get_end_reason(self) -> EndReason | None:
        # Why the last conversation ended; None before the first one ends.
        with self._lock:
            return self._end_reason

    def add(self, person: Person) -> None:
        with self._lock:
            for p in self._members:
                if p.name == person.name:
                    raise ValueError(f"{person.name!r} is already in the circle")
                if p.id == person.id:
                    raise ValueError(f"id {person.id!r} is already in the circle")
            # Keep every speaker in the transcript window.
            self._context_turns = max(self._context_turns, len(self._members) + 1)
            self._members.append(person)
            self._pending.append((person, "join"))

    def remove(self, who: Person | str) -> None:
        with self._lock:
            member = self._find(who)
            if member is None:
                raise KeyError(f"{_name_of(who)!r} is not in the circle")
            if (member, "join") in self._pending:
                # Never got to speak: leave quietly.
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

    def get_member(self, who: str) -> Person | None:
        with self._lock:
            return self._find(who)

    def has_member(self, who: Person | str) -> bool:
        with self._lock:
            return self._find(who) is not None

    def get_root(self) -> Person | None:
        with self._lock:
            return self._effective_root()

    def set_root(self, who: Person | str | None) -> None:
        with self._lock:
            if who is None:
                self._root = None
                return
            member = self._find(who)
            if member is None:
                raise KeyError(f"{_name_of(who)!r} is not in the circle")
            self._root = member

    def get_vibe(self) -> str | None:
        with self._lock:
            return self._vibe

    def set_vibe(self, vibe: str | None) -> None:
        with self._lock:
            self._vibe = vibe

    def get_context_turns(self) -> int:
        return self._context_turns

    def __len__(self) -> int:
        return len(self._members)

    def __contains__(self, who: object) -> bool:
        return isinstance(who, (str, Person)) and self.has_member(who)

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
            self._topic = prompt
            self._topic_changed = False
            self._topic_by = None
        recent: deque[Message] = deque()
        reason: EndReason = "error"
        try:
            self._emit(self._event(ConversationStarted))
            reason = yield from self._talk(opener, max_turns, recent)
        except GeneratorExit:
            # The caller stopped iterating (break, close, garbage collected).
            reason = "closed"
            raise
        finally:
            # Every start gets an end, however the conversation stops.
            self._emit(self._event(ConversationEnded, reason=reason, recent=tuple(recent)))
            with self._lock:
                self._running = False
                self._end_reason = reason
                self._stop.clear()
        yield Ended(reason=reason)

    def _talk(
        self, opener: Person, max_turns: int, recent: deque[Message]
    ) -> Generator[ConversationEvent, None, EndReason]:
        # One speaker per turn; each hears everything said before them.
        last = Message(speaker=None, content=self.get_topic(), recipients=[opener.name])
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
            if changed := self._announce_topic():
                yield changed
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
                    self._emit(self._event(MemberJoined, person=speaker, recent=tuple(recent)))
                    yield Joined(person=speaker.name, person_id=speaker.id)
            else:
                speaker = self._turn_policy.next_speaker(
                    self.get_members(), last, lull=lulls > 0
                )
                if speaker is None:
                    # Nobody picked it up: silence. Enough of those and it's over.
                    lulls += 1
                    if self._max_lulls is not None and lulls > self._max_lulls:
                        reason = "lull"
                        break
                    yield Silence()
                    continue

            yield Thinking(person=speaker.name, person_id=speaker.id)
            reply = None
            if not self._stop.is_set():
                scene = self._scene(speaker, recent)
                instruction = (
                    self._prompts.transition(scene, transition[1]) if transition
                    else self._prompts.turn(scene, last, lull=lulls > 0)
                )
                reply = speaker.utter(instruction, Reply)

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
            self._forget_overflow(recent)
            self._emit(self._event(
                MemberSpoke, speaker=speaker, message=last, recent=tuple(recent)
            ))
            yield Spoke(person_id=speaker.id, message=last, gesture=reply.gesture)
            turn += 1
            lulls = 0
            leaving = reply.leaving or (transition is not None and transition[1] == "leave")
            if opened and not leaving and (proposed := (reply.new_topic or "").strip()):
                self._change_topic(proposed, by=speaker)
                if changed := self._announce_topic():
                    yield changed
            if leaving:
                with self._lock:
                    self._drop(speaker)
                self._emit(self._event(MemberLeft, person=speaker, recent=tuple(recent)))
                yield Left(person=speaker.name, person_id=speaker.id)
        return reason

    def _change_topic(self, topic: str, *, by: Person | None) -> None:
        with self._lock:
            if topic == self._topic:
                return
            self._topic = topic
            self._topic_by = by
            self._topic_changed = self._running

    def _announce_topic(self) -> NewTopic | None:
        with self._lock:
            changed, self._topic_changed = self._topic_changed, False
            topic, by = self._topic, self._topic_by
        if not changed or topic is None:
            return None
        self._emit(self._event(TopicChanged, by=by))  # its `topic` is the new one
        if by is None:
            return NewTopic(topic=topic)
        return NewTopic(topic=topic, person=by.name, person_id=by.id)

    def _forget_overflow(self, recent: deque[Message]) -> None:
        with self._lock:
            window = self._context_turns
        forgotten = [recent.popleft() for _ in range(len(recent) - window)]
        if forgotten:
            self._emit(self._event(LinesForgotten, lines=tuple(forgotten)))

    def _event(self, kind: type[E], **fields: Any) -> E:
        # Every event carries the same snapshot, plus its own fields.
        members = tuple(self.get_members())
        return kind(circle=self, topic=self.get_topic(), members=members, **fields)

    def _emit(self, event: CircleEvent) -> None:
        self._hooks.emit(event)

    def _requeue(self, unspoken: tuple[Person, Transition]) -> None:
        # A join/leave that never got its turn stays pending, ahead of newer ones.
        with self._lock:
            self._pending.insert(0, unspoken)

    def _find(self, who: Person | str) -> Person | None:
        # Caller holds self._lock. A person, or an id or name (ids win).
        if not isinstance(who, str):
            return who if who in self._members else None
        by_id = next((p for p in self._members if p.id == who), None)
        return by_id or next((p for p in self._members if p.name == who), None)

    def _drop(self, person: Person) -> None:
        # Caller holds self._lock. Nothing of theirs stays queued, and a
        # returning person doesn't quietly get the opener spot back.
        if person in self._members:
            self._members.remove(person)
        self._pending = [t for t in self._pending if t[0] is not person]
        if self._root is person:
            self._root = None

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

    def _scene(self, speaker: Person, recent: deque[Message]) -> Scene:
        # One snapshot for both the hooks and the prompt, so they see the same members.
        prompting = self._event(PromptBuilding, speaker=speaker, recent=tuple(recent))
        self._emit(prompting)
        return Scene(
            speaker=speaker,
            topic=prompting.topic,
            vibe=self.get_vibe(),
            members=prompting.members,
            recent=prompting.recent,
            sections=tuple(prompting.sections),
        )
