from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol

from strands.models import BedrockModel

DEFAULT_BEDROCK_MODEL_ID = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
DEFAULT_BEDROCK_REGION = "us-east-1"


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
    region: str | None = None
    params: dict[str, Any] = field(default_factory=dict)


def build_model(config: ModelConfig | None = None) -> Model:
    cfg = config or ModelConfig()

    if cfg.provider is Provider.BEDROCK:
        return BedrockModel(
            model_id=cfg.model_id or DEFAULT_BEDROCK_MODEL_ID,
            region_name=cfg.region or DEFAULT_BEDROCK_REGION,
            **cfg.params,
        )

    if cfg.provider is Provider.ANTHROPIC:
        raise NotImplementedError("Anthropic provider not wired yet")

    if cfg.provider is Provider.OPENAI:
        raise NotImplementedError("OpenAI provider not wired yet")

    if cfg.provider is Provider.OLLAMA:
        raise NotImplementedError("Ollama (local) provider not wired yet")

    raise ValueError(f"Unknown provider: {cfg.provider!r}")
