from __future__ import annotations

from collections import deque
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel, Field

from yap.person import Person

BROADCAST = "*"
MAX_PARALLEL_REPLIES = 8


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
        members: list[Person],
        *,
        vibe: str | None = None,
        root: Person | None = None,
        max_pending: int = 32,
        context_turns: int = 10,
    ) -> None:
        if not members:
            raise ValueError("Circle must have at least one member")
        if root is None:
            root = members[0]
        if root not in members:
            raise ValueError("root must be one of members")
        names = [p.name for p in members]
        if len(set(names)) != len(names):
            raise ValueError("members must have unique names")
        if context_turns < len(members):
            raise ValueError(
                f"context_turns ({context_turns}) must be >= number of members "
                f"({len(members)}) so every speaker fits in the window"
            )

        self.members = members
        self.vibe = vibe
        self.root = root
        self.max_pending = max_pending
        self.context_turns = context_turns
        self._by_name: dict[str, Person] = {p.name: p for p in members}

    def converse(self, prompt: str, *, max_turns: int = -1) -> Iterator[Message]:
        recent: deque[Message] = deque(maxlen=self.context_turns)
        queue: deque[Message] = deque()
        queue.append(Message(speaker=None, content=prompt, recipients=[self.root.name]))

        turn = 0
        while queue and (max_turns < 0 or turn < max_turns):
            msg = queue.popleft()
            responders = self._resolve_recipients(msg.recipients, exclude=msg.speaker)
            if not responders:
                continue

            with ThreadPoolExecutor(
                max_workers=min(len(responders), MAX_PARALLEL_REPLIES)
            ) as pool:
                replies = list(pool.map(
                    lambda p: self._prompt_speaker(p, msg, recent),
                    responders,
                ))

            for speaker, reply in zip(responders, replies):
                stamped = Message(
                    speaker=speaker.name,
                    content=reply.content,
                    recipients=reply.recipients,
                )
                recent.append(stamped)
                yield stamped
                turn += 1
                if max_turns >= 0 and turn >= max_turns:
                    break
                if stamped.recipients and len(queue) < self.max_pending:
                    queue.append(stamped)

    def _resolve_recipients(
        self, names: list[str], *, exclude: str | None
    ) -> list[Person]:
        candidates = [p for p in self.members if p.name != exclude]
        if BROADCAST in names:
            return candidates
        allowed = {p.name for p in candidates}
        return [self._by_name[n] for n in names if n in allowed]

    def _prompt_speaker(
        self,
        speaker: Person,
        msg: Message,
        recent: deque[Message],
    ) -> Message:
        header = self._render_header(speaker)
        if not recent:
            instruction = (
                f"{header}\n\n"
                f"You are opening a group conversation on this topic:\n\n"
                f"{msg.content}\n\n"
                f"Speak to the group."
            )
        else:
            last = recent[-1]
            if BROADCAST in last.recipients:
                addressed = "The last message was addressed to the whole group."
            elif speaker.name in last.recipients:
                addressed = "The last message was addressed to you specifically."
            else:
                addressed = (
                    f"You are overhearing a message addressed to "
                    f"{', '.join(last.recipients)}."
                )
            instruction = (
                f"{header}\n\n"
                f"{self._render_transcript(recent)}\n\n"
                f"{addressed}\n\n"
                f"It is your turn. Respond in character."
            )

        return speaker.utter(instruction, Message)

    def _render_header(self, speaker: Person) -> str:
        parts = []
        if self.vibe:
            parts.append(f"Setting: {self.vibe}")
        parts.append(self._render_roster(speaker))
        return "\n\n".join(parts)

    def _render_roster(self, speaker: Person) -> str:
        lines = ["Members present:"]
        for p in self.members:
            if p is speaker:
                continue
            desc = f" — {p.public_description}" if p.public_description else ""
            lines.append(f"- {p.name}{desc}")
        return "\n".join(lines)

    def _render_transcript(self, recent: deque[Message]) -> str:
        lines = []
        for m in recent:
            target = "everyone" if BROADCAST in m.recipients else ", ".join(m.recipients)
            speaker = m.speaker or "(prompt)"
            lines.append(f"{speaker} → {target}: {m.content}")
        return "\n".join(lines)
