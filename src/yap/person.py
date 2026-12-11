"""Person: the basic unit in yap.

A Person wraps a Strands Agent with an identity (name) and whatever extras the
domain needs on top of raw agent behavior.
"""
from __future__ import annotations

from typing import Any

from strands import Agent

from yap.models import ModelConfig, build_model


class Person:
    def __init__(
        self,
        name: str,
        *,
        system_prompt: str | None = None,
        model_config: ModelConfig | None = None,
        tools: list[Any] | None = None,
    ) -> None:
        self.name = name
        self.agent = Agent(
            model=build_model(model_config),
            system_prompt=system_prompt,
            tools=tools or [],
        )

    def speak(self, message: str) -> Any:
        """Send a message to this person and return the agent's result."""
        return self.agent(message)

    def __call__(self, message: str) -> Any:
        return self.speak(message)

    def __repr__(self) -> str:
        return f"Person(name={self.name!r})"
