from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from yap.circle.dialogue import BROADCAST, Message, Transition, render_transcript

if TYPE_CHECKING:
    from yap.person import Person


@dataclass(frozen=True)
class Scene:
    speaker: Person
    topic: str
    vibe: str | None
    members: tuple[Person, ...]
    recent: tuple[Message, ...]
    sections: tuple[str, ...]


@runtime_checkable
class Prompts(Protocol):
    def turn(self, scene: Scene, last: Message, *, lull: bool) -> str: ...

    def transition(self, scene: Scene, kind: Transition) -> str: ...


class DefaultPrompts:
    def turn(self, scene: Scene, last: Message, *, lull: bool) -> str:
        if lull:
            body = (
                f"{render_transcript(scene.recent)}\n\n"
                f"Nobody picked up on that last line; there's a pause in the conversation. "
                f"Break the silence: pick the thread back up, or move the group onto something new."
            )
        elif last.speaker is None:
            body = "You are opening the conversation on the topic above. Speak to everyone."
        else:
            if BROADCAST in last.recipients:
                addressed = "The message you are responding to was addressed to everyone."
            elif scene.speaker.name in last.recipients:
                addressed = "The message you are responding to was addressed to you specifically."
            else:
                addressed = (
                    f"You are overhearing a message addressed to "
                    f"{', '.join(last.recipients)}."
                )
            body = (
                f"{render_transcript(scene.recent)}\n\n"
                f"{addressed}\n\n"
                f"It is your turn. Respond in character."
            )
        return self._compose(scene, body)

    def transition(self, scene: Scene, kind: Transition) -> str:
        transcript = (
            render_transcript(scene.recent) if scene.recent else "(Nobody has said anything yet.)"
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
        return self._compose(scene, f"{transcript}\n\n{cue}")

    def _compose(self, scene: Scene, body: str) -> str:
        parts = []
        if scene.vibe:
            parts.append(scene.vibe)
        if scene.topic:
            parts.append(f"What the group is talking about right now:\n{scene.topic}")
        lines = ["Members present:"]
        for p in scene.members:
            desc = f" — {p.public_description}" if p.public_description else ""
            you = " (you)" if p is scene.speaker else ""
            lines.append(f"- {p.name}{you}{desc}")
        parts.append("\n".join(lines))
        parts.extend(scene.sections)
        parts.append(body)
        # Last, so it's the freshest instruction and wins over a general vibe.
        if notes := scene.speaker.personality_notes():
            parts.append(notes)
        return "\n\n".join(parts)
