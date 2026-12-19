from __future__ import annotations

from pydantic import BaseModel, Field
from strands import Agent

from yap.hooks.events import Forgot, Prompting, Started
from yap.hooks.registry import HookRegistry
from yap.llm import ModelConfig, build_model
from yap.circle.message import Message, render_transcript

SCRIBE_PERSONA = (
    "You keep running notes on a group conversation. Neutral, third person, "
    "factual: who said what, where people stand, running jokes and grudges. "
    "No commentary of your own."
)


class _Summary(BaseModel):
    summary: str = Field(..., description="The whole conversation so far, under 100 words.")


class Scribe:
    """Keeps a running summary of what fell out of the transcript window, and shows
    it to every speaker. One model call per `fold_every` forgotten lines.

    Lines not yet folded in are shown as-is, so nothing said is ever missing from
    the prompt. Keeps state for one conversation at a time: one Scribe per circle.
    """

    def __init__(self, *, brain: ModelConfig | None = None, fold_every: int = 10) -> None:
        self._brain = brain
        self._fold_every = max(1, fold_every)
        self._agent: Agent | None = None  # built on first use
        self.summary: str | None = None
        self._unfolded: list[Message] = []

    def recap(self) -> str | None:
        # Everything before the transcript window: the summary, then what's not in it yet.
        parts = [p for p in (self.summary, render_transcript(self._unfolded)) if p]
        return "\n\n".join(parts) or None

    def register(self, hooks: HookRegistry) -> None:
        hooks.add(self._reset)
        hooks.add(self._fold)
        hooks.add(self._add_notes)

    def _reset(self, event: Started) -> None:
        self.summary = None
        self._unfolded = []

    def _fold(self, event: Forgot) -> None:
        self._unfolded.extend(event.lines)
        if len(self._unfolded) < self._fold_every:
            return
        if self._agent is None:
            self._agent = Agent(
                model=build_model(self._brain),
                system_prompt=SCRIBE_PERSONA,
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

    def _add_notes(self, event: Prompting) -> None:
        if recap := self.recap():
            event.sections.append(f"Earlier in this conversation:\n{recap}")
