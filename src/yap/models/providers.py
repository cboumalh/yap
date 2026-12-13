"""Model provider interface.

Centralizes construction of Strands model instances so callers can request a
model by provider name without importing a specific backend. Bedrock is the
default; add branches for other providers as needed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol

from strands.models import BedrockModel


class Provider(StrEnum):
    BEDROCK = "bedrock"
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    OLLAMA = "ollama"


class Model(Protocol):
    """Structural type for a Strands model instance."""


@dataclass(frozen=True)
class ModelConfig:
    provider: Provider = Provider.BEDROCK
    model_id: str | None = None
    params: dict[str, Any] = field(default_factory=dict)


def build_model(config: ModelConfig | None = None) -> Model:
    cfg = config or ModelConfig()

    if cfg.provider is Provider.BEDROCK:
        return BedrockModel(
            model_id=cfg.model_id,
            **cfg.params,
        )

    if cfg.provider is Provider.ANTHROPIC:
        raise NotImplementedError("Anthropic provider not wired yet")

    if cfg.provider is Provider.OPENAI:
        raise NotImplementedError("OpenAI provider not wired yet")

    if cfg.provider is Provider.OLLAMA:
        raise NotImplementedError("Ollama (local) provider not wired yet")

    raise ValueError(f"Unknown provider: {cfg.provider!r}")
