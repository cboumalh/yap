from __future__ import annotations

from pydantic import BaseModel, Field
from strands import Agent

from yap.circle.dialogue import Message, render_transcript
from yap.circle.hooks import ConversationStarted, LinesForgotten, PromptBuilding
from yap.hooks.registry import HookRegistry
from yap.llm import ModelConfig, build_model

RECAP_PERSONA = (
    "You keep running notes on a group conversation. Neutral, third person, "
    "factual: who said what, where people stand, running jokes and grudges. "
    "No commentary of your own."
)


class _Summary(BaseModel):
    summary: str = Field(..., description="The whole conversation so far, under 100 words.")


class Recap:
    # Lines that fall out of the prompt window are folded into a running
    # summary, so people still know what was said earlier.
    def __init__(self, *, brain: ModelConfig | None = None, fold_every: int = 10) -> None:
        self._brain = brain
        self._fold_every = max(1, fold_every)
        self._agent: Agent | None = None  # built on first use
        self.summary: str | None = None
        self._unfolded: list[Message] = []

    def recap(self) -> str | None:
        # Everything before the prompt window: the summary, then what's not in it yet.
        parts = [p for p in (self.summary, render_transcript(self._unfolded)) if p]
        return "\n\n".join(parts) or None

    def register(self, hooks: HookRegistry) -> None:
        hooks.add(self._start)
        hooks.add(self._fold)
        hooks.add(self._add_notes)

    def _start(self, event: ConversationStarted) -> None:
        self.summary = None
        self._unfolded = []

    def _fold(self, event: LinesForgotten) -> None:
        self._unfolded.extend(event.lines)
        if len(self._unfolded) < self._fold_every:
            return
        if self._agent is None:
            self._agent = Agent(
                model=build_model(self._brain),
                system_prompt=RECAP_PERSONA,
                callback_handler=None,
            )
        instruction = (
            f"Topic:\n{event.topic}\n\n"
            f"Summary so far:\n{self.summary or '(nothing yet)'}\n\n"
            f"What was said next:\n{render_transcript(self._unfolded)}\n\n"
            f"Rewrite the summary so it covers everything, under 100 words."
        )
        self._agent.messages = []
        # If this raises, the lines stay unfolded and are tried again next time.
        self.summary = self._agent.structured_output(_Summary, instruction).summary
        self._unfolded = []

    def _add_notes(self, event: PromptBuilding) -> None:
        if recap := self.recap():
            event.sections.append(f"Earlier in this conversation:\n{recap}")
