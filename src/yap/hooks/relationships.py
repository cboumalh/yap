from __future__ import annotations

from yap.hooks.events import Prompting, Said
from yap.hooks.registry import HookRegistry


class Relationships:
    """Tells each speaker how they know the others, and records who has met whom."""

    def register(self, hooks: HookRegistry) -> None:
        hooks.add(self._record_meeting)
        hooks.add(self._add_notes)

    def _record_meeting(self, event: Said) -> None:
        # Everyone here heard the speaker, and the speaker saw everyone here.
        for p in event.members:
            p.meet(event.speaker.name)
            event.speaker.meet(p.name)

    def _add_notes(self, event: Prompting) -> None:
        if notes := event.speaker.relationship_notes([p.name for p in event.members]):
            event.sections.append(notes)
