"""Person: the basic unit in yap.

A Person wraps a Strands Agent with an identity (name) and whatever extras the
domain needs on top of raw agent behavior.
"""
from __future__ import annotations

from typing import Any, TypeVar

from pydantic import BaseModel
from strands import Agent

from yap.llm import ModelConfig, build_model

T = TypeVar("T", bound=BaseModel)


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
        return self.agent(message)

    def respond(self, instruction: str, schema: type[T]) -> T:
        self.agent.messages = []
        return self.agent.structured_output(schema, instruction)

    def __call__(self, message: str) -> Any:
        return self.speak(message)

    def __repr__(self) -> str:
        return f"Person(name={self.name!r})"
