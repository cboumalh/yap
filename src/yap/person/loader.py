from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from yap.llm import ModelConfig
from yap.person.memory import ListMemoryStore, Memory
from yap.person.person import Person
from yap.person.personality import Personality
from yap.person.relationship import Relationship


class PersonFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str | None = None
    name: str
    persona: str | None = None
    public_description: str | None = None
    brain: ModelConfig | None = None
    personality: Personality = Field(default_factory=Personality)
    knows: dict[str, Relationship] = Field(
        default_factory=dict,
        description="How they know others, keyed by the other person's id.",
    )
    memories: list[Memory] = Field(default_factory=list)


def load_person(path: str | Path) -> Person:
    path = Path(path)
    try:
        spec = PersonFile.model_validate(yaml.safe_load(path.read_text()) or {})
    except ValidationError as e:
        raise ValueError(f"{path}: {e}") from e
    person = Person(
        spec.name,
        # The file name is the id unless the file says otherwise.
        id=spec.id or path.stem,
        persona=spec.persona,
        public_description=spec.public_description,
        brain=spec.brain,
        personality=spec.personality,
        memory=ListMemoryStore(spec.memories),
    )
    person.relationships.update(spec.knows)
    return person


def load_people(folder: str | Path) -> dict[str, Person]:
    people: dict[str, Person] = {}
    files = sorted([*Path(folder).glob("*.yaml"), *Path(folder).glob("*.yml")])
    for path in files:
        person = load_person(path)
        if person.id in people:
            raise ValueError(f"{path}: id {person.id!r} is already taken")
        people[person.id] = person
    return people
