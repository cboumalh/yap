from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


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
