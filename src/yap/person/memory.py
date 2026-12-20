from __future__ import annotations

import threading
from collections import deque
from collections.abc import Iterable
from typing import Protocol, runtime_checkable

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


@runtime_checkable
class MemoryStore(Protocol):
    def add(self, memory: Memory) -> None: ...

    def recent(self, limit: int) -> list[Memory]: ...


class ListMemoryStore:
    def __init__(
        self, memories: Iterable[Memory] = (), *, max_size: int | None = None
    ) -> None:
        if max_size is not None and max_size < 1:
            raise ValueError("max_size must be at least 1")
        self._lock = threading.Lock()
        self._memories: deque[Memory] = deque(memories, maxlen=max_size)

    def add(self, memory: Memory) -> None:
        with self._lock:
            self._memories.append(memory)

    def recent(self, limit: int) -> list[Memory]:
        if limit <= 0:
            return []
        with self._lock:
            return list(self._memories)[-limit:]

    def __len__(self) -> int:
        return len(self._memories)
