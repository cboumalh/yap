"""Person: the basic unit in yap.

A Person wraps a Strands Agent with an identity (name) and whatever extras the
domain needs on top of raw agent behavior.
"""
from __future__ import annotations

from typing import Any, TypeVar
from uuid import uuid4

from pydantic import BaseModel, Field
from strands import Agent

from yap.llm import ModelConfig, build_model
from yap.person.memory import ListMemoryStore, Memory, MemoryStore
from yap.person.personality import Personality
from yap.person.relationship import Relationship

T = TypeVar("T", bound=BaseModel)


class _Note(BaseModel):
    note: str = Field(
        ...,
        description="A private note to yourself, in your own voice: one or two sentences.",
    )


class Person:
    def __init__(
        self,
        name: str,
        *,
        id: str | None = None,
        persona: str | None = None,
        public_description: str | None = None,
        brain: ModelConfig | None = None,
        skills: list[Any] | None = None,
        personality: Personality | None = None,
        memory: MemoryStore | None = None,
    ) -> None:
        self.name = name
        # Stable identity: names are for display and can repeat across circles.
        self.id = id or uuid4().hex
        self.public_description = public_description
        self.personality = personality or Personality()
        # Keyed by the other person's id.
        self.relationships: dict[str, Relationship] = {}
        self.memory: MemoryStore = memory if memory is not None else ListMemoryStore()
        self._model = build_model(brain)
        self._persona = persona
        self._skills = list(skills or [])
        self.agent = self._build_agent()

    def chat(self, message: str) -> Any:
        return self.agent(message)

    def utter(self, instruction: str, schema: type[T]) -> T:
        agent = self._build_agent()
        return agent.structured_output(schema, instruction)

    def _build_agent(self) -> Agent:
        return Agent(
            model=self._model,
            system_prompt=self._persona,
            tools=self._skills,
            callback_handler=None,
        )

    def interrupt_urge(self) -> float:
        return self.personality.interrupt_chance

    def respond_urge(self) -> float:
        return self.personality.responsiveness

    def stamina(self) -> float:
        return self.personality.stamina

    def personality_notes(self) -> str:
        return self.personality.notes()

    def know(self, other: Person, relationship: Relationship) -> None:
        if other.id != self.id:
            self.relationships[other.id] = relationship

    def relationship_with(self, other: Person) -> Relationship | None:
        return self.relationships.get(other.id)

    def relationship_notes(self, present: list[Person]) -> str:
        known, strangers = [], []
        for other in present:
            if other.id == self.id:
                continue
            rel = self.relationship_with(other)
            if rel is None:
                strangers.append(other.name)
            else:
                known.append(f"- {other.name}: {rel.describe()}")
        lines = []
        if known:
            lines.append("How you know the people here:\n" + "\n".join(known))
        if strangers:
            lines.append(f"You haven't met {', '.join(strangers)} before.")
        return "\n\n".join(lines)

    def remember(self, memory: Memory) -> None:
        self.memory.add(memory)

    def reflect(
        self,
        topic: str,
        transcript: str,
        *,
        earlier: str | None = None,
        people: tuple[str, ...] = (),
    ) -> Memory:
        # Turn a conversation they were in into a memory, in their own voice.
        before = f"How it went before that:\n{earlier}\n\n" if earlier else ""
        instruction = (
            f"You just took part in a conversation about:\n\n{topic}\n\n"
            f"{before}"
            f"The last stretch:\n{transcript}\n\n"
            f"Write a private note to yourself about how it went, in your own voice: "
            f"what stuck with you, who you clicked or clashed with. One or two sentences."
        )
        note = self.utter(instruction, _Note).note
        memory = Memory(note=note, topic=topic, people=people)
        self.remember(memory)
        return memory

    def memory_notes(self, limit: int = 3) -> str:
        # Only the latest few, so the prompt stays the same size however long they live.
        recent = self.memory.recent(limit)
        if not recent:
            return ""
        return "What you remember from earlier:\n" + "\n".join(
            f"- {m.describe()}" for m in recent
        )

    def meet(self, other: Person) -> None:
        if other.id != self.id and other.id not in self.relationships:
            self.relationships[other.id] = Relationship(familiarity="met")

    def __call__(self, message: str) -> Any:
        return self.chat(message)

    def __repr__(self) -> str:
        return f"Person(name={self.name!r}, id={self.id!r})"
