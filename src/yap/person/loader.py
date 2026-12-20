from __future__ import annotations

from collections.abc import Iterable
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
    return _build(_read(Path(path)))


def load_people(folder: str | Path, only: Iterable[str] | None = None) -> dict[str, Person]:
    specs: dict[str, PersonFile] = {}
    files = sorted([*Path(folder).glob("*.yaml"), *Path(folder).glob("*.yml")])
    for path in files:
        spec = _read(path)
        if spec.id in specs:
            raise ValueError(f"{path}: id {spec.id!r} is already taken")
        specs[spec.id] = spec
    if only is None:
        return {id: _build(spec) for id, spec in specs.items()}

    by_name = {spec.name: spec for spec in specs.values()}
    people: dict[str, Person] = {}
    for key in only:
        spec = specs.get(key) or by_name.get(key)
        if spec is None:
            raise KeyError(f"no one in {folder} with id or name {key!r}")
        people.setdefault(spec.id, _build(spec))
    return people


def _read(path: Path) -> PersonFile:
    try:
        spec = PersonFile.model_validate(yaml.safe_load(path.read_text()) or {})
    except ValidationError as e:
        raise ValueError(f"{path}: {e}") from e
    # The file name is the id unless the file says otherwise.
    return spec.model_copy(update={"id": spec.id or path.stem})


def _build(spec: PersonFile) -> Person:
    person = Person(
        spec.name,
        id=spec.id,
        persona=spec.persona,
        public_description=spec.public_description,
        brain=spec.brain,
        personality=spec.personality,
        memory=ListMemoryStore(spec.memories),
    )
    person.relationships.update(spec.knows)
    return person
