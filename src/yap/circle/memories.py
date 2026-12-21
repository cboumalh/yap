from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel, Field

from yap.circle.dialogue import render_transcript
from yap.circle.hooks import ConversationEnded, MemberLeft, PromptBuilding
from yap.hooks.registry import HookRegistry
from yap.person import Memory, Person

log = logging.getLogger(__name__)


class _Note(BaseModel):
    note: str = Field(
        ...,
        description="A private note to yourself, in your own voice: one or two sentences.",
    )


class Memories:
    # When someone leaves, or the conversation ends, they reflect on it and keep
    # a memory they carry into later conversations.
    def __init__(self, *, limit: int = 3) -> None:
        self._limit = limit

    def register(self, hooks: HookRegistry) -> None:
        hooks.add(self._on_leave)
        hooks.add(self._on_end)
        hooks.add(self._add_notes)

    def _on_leave(self, event: MemberLeft) -> None:
        self._reflect(event, event.person)

    def _on_end(self, event: ConversationEnded) -> None:
        if event.reason in ("closed", "error"):
            return
        if len(event.members) == 1:
            self._reflect(event, event.members[0])
            return
        # Independent calls, one per person: run them side by side.
        with ThreadPoolExecutor(max_workers=max(1, len(event.members))) as pool:
            for p in event.members:
                pool.submit(self._reflect, event, p)

    def _add_notes(self, event: PromptBuilding) -> None:
        if notes := event.speaker.memory_notes(self._limit):
            event.sections.append(notes)

    def _reflect(self, event: MemberLeft | ConversationEnded, person: Person) -> None:
        if not event.recent:
            return
        people = tuple(p.name for p in event.members if p.id != person.id)
        instruction = (
            f"You just took part in a conversation about:\n\n{event.topic}\n\n"
            f"The last stretch of it:\n{render_transcript(event.recent)}\n\n"
            f"Write a private note to yourself about how it went, in your own voice: "
            f"what stuck with you, who you clicked or clashed with. One or two sentences."
        )
        try:
            note = person.utter(instruction, _Note).note
            person.remember(Memory(note=note, topic=event.topic, people=people))
        except Exception:
            # Pool threads would swallow it silently; say so instead.
            log.warning("couldn't write a memory for %s", person.name, exc_info=True)
