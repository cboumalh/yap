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
    stamina: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="How long they last in a conversation: 0 tires quickly, 1 never tires.",
    )

    def notes(self) -> str:
        return " ".join(filter(None, [
            self.verbosity_note(),
        ]))

    def verbosity_note(self) -> str | None:
        # Every band, the default included, gives a length: left alone, models
        # talk in paragraphs. Word counts steer length better than adjectives.
        # Spoken lines, so never paragraphs, even for the long-winded.
        return band(self.verbosity, [
            (0.2, "You talk in tiny bursts: a few words, under 10."),
            (0.4, "You keep it short: one sentence, about 10-20 words."),
            (0.6, "Talk like a normal person in a group: a sentence or two, about 15-30 words."),
            (0.8, "You say a bit more than most: two or three sentences, about 30-50 words."),
            (INF, "You're long-winded and go on tangents, but it's still one spoken turn: "
                  "about 50-80 words, no paragraphs."),
        ])
