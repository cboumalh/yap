from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class Memory(BaseModel):
    model_config = ConfigDict(frozen=True)

    note: str = Field(description="What they took away from it, in their own words.")
    topic: str | None = Field(default=None, description="What the conversation was about.")
    people: tuple[str, ...] = Field(
        default=(),
        description="Who else was in it.",
    )

    def describe(self) -> str:
        with_ = f" (with {', '.join(self.people)})" if self.people else ""
        return f"{self.note}{with_}"
