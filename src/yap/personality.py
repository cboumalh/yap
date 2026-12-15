from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from yap._bands import INF, band


class Personality(BaseModel):
    model_config = ConfigDict(frozen=True)

    interrupt_chance: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Odds of jumping in on a message addressed to someone else.",
    )
    responsiveness: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Odds of responding when spoken to, or of breaking a silence.",
    )
    verbosity: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="How much they say per turn: 0 is a few words, 1 is a ramble.",
    )

    def notes(self) -> str:
        return " ".join(filter(None, [
            self.verbosity_note(),
        ]))

    def verbosity_note(self) -> str | None:
        return band(self.verbosity, [
            (0.2, "You talk in tiny bursts: a few words, never more than one short sentence."),
            (0.4, "You keep it short: a sentence or two at most."),
            (0.6, None),
            (0.8, "You tend to say a bit more than most: a few sentences when you talk."),
            (INF, "You're long-winded. You ramble, go on tangents, and take your time "
                  "getting to the point."),
        ])
