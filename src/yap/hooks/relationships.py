from __future__ import annotations

from yap.hooks.events import MemberSpoke, PromptBuilding
from yap.hooks.registry import HookRegistry


class Relationships:
    def register(self, hooks: HookRegistry) -> None:
        hooks.add(self._record_meeting)
        hooks.add(self._add_notes)

    def _record_meeting(self, event: MemberSpoke) -> None:
        # Everyone here heard the speaker, and the speaker saw everyone here.
        for p in event.members:
            p.meet(event.speaker.name)
            event.speaker.meet(p.name)

    def _add_notes(self, event: PromptBuilding) -> None:
        if notes := event.speaker.relationship_notes([p.name for p in event.members]):
            event.sections.append(notes)
