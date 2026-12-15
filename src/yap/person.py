"""Person: the basic unit in yap.

A Person wraps a Strands Agent with an identity (name) and whatever extras the
domain needs on top of raw agent behavior.
"""
from __future__ import annotations

from typing import Any, TypeVar

from pydantic import BaseModel
from strands import Agent

from yap.llm import ModelConfig, build_model
from yap.personality import Personality
from yap.relationship import Relationship

T = TypeVar("T", bound=BaseModel)


class Person:
    def __init__(
        self,
        name: str,
        *,
        system_prompt: str | None = None,
        public_description: str | None = None,
        model_config: ModelConfig | None = None,
        tools: list[Any] | None = None,
        personality: Personality | None = None,
        relationships: dict[str, Relationship] | None = None,
    ) -> None:
        self.name = name
        self.public_description = public_description
        self.personality = personality or Personality()
        self.relationships: dict[str, Relationship] = dict(relationships or {})
        self.agent = Agent(
            model=build_model(model_config),
            system_prompt=system_prompt,
            tools=tools or [],
            callback_handler=None,
        )

    def chat(self, message: str) -> Any:
        return self.agent(message)

    def utter(self, instruction: str, schema: type[T]) -> T:
        saved = self.agent.messages
        self.agent.messages = []
        try:
            return self.agent.structured_output(schema, instruction)
        finally:
            self.agent.messages = saved

    def interrupt_urge(self) -> float:
        return self.personality.interrupt_chance

    def respond_urge(self) -> float:
        return self.personality.responsiveness

    def personality_notes(self) -> str:
        return self.personality.notes()

    def relationship_notes(self, present: list[str]) -> str:
        known, strangers = [], []
        for name in present:
            if name == self.name:
                continue
            rel = self.relationships.get(name)
            if rel is None:
                strangers.append(name)
            else:
                known.append(f"- {name}: {rel.describe()}")
        lines = []
        if known:
            lines.append("How you know the people here:\n" + "\n".join(known))
        if strangers:
            lines.append(f"You haven't met {', '.join(strangers)} before.")
        return "\n\n".join(lines)

    def meet(self, name: str) -> None:
        if name != self.name and name not in self.relationships:
            self.relationships[name] = Relationship(familiarity="met")

    def __call__(self, message: str) -> Any:
        return self.chat(message)

    def __repr__(self) -> str:
        return f"Person(name={self.name!r})"
