from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from yap._bands import INF, band

Familiarity = Literal["met", "acquaintance", "friend"]


class Relationship(BaseModel):
    model_config = ConfigDict(frozen=True)

    familiarity: Familiarity = "acquaintance"
    affinity: float = Field(
        default=0.0,
        ge=-1.0,
        le=1.0,
        description="-1 can't stand them, 0 neutral, 1 adores them.",
    )
    notes: tuple[str, ...] = Field(
        default=(),
        description="Things this person knows or thinks about them.",
    )

    def describe(self) -> str:
        parts = [self.familiarity_note(), self.affinity_note(), *self.notes]
        return "; ".join(p for p in parts if p)

    def familiarity_note(self) -> str:
        return {
            "met": "you've crossed paths before",
            "acquaintance": "you know them a bit",
            "friend": "a good friend",
        }[self.familiarity]

    def affinity_note(self) -> str | None:
        return band(self.affinity, [
            (-0.6, "you can't stand them"),
            (-0.2, "they rub you the wrong way"),
            (0.2, None),
            (0.6, "you like them"),
            (INF, "you're very fond of them"),
        ])
