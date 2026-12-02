"""Shared data types and provider interfaces.

Every provider-specific component sits behind one of the Protocols below so it can be swapped
via configuration and benchmarked.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol

LANGUAGES = ("hi", "mr", "en")


class Intent(str, Enum):
    CROP_ADVICE = "crop_advice"
    PEST_DISEASE = "pest_disease"
    SCHEME = "scheme"
    MARKET_PRICE = "market_price"
    WEATHER = "weather"
    OTHER = "other"


class Action(str, Enum):
    ANSWER = "ANSWER"
    ASK_TO_REPEAT = "ASK_TO_REPEAT"
    REFUSE = "REFUSE"


@dataclass
class Transcript:
    text: str
    language: str
    confidence: float


@dataclass
class Understanding:
    intent: Intent
    entities: dict[str, str]
    normalized_query: str
    language: str
    is_dosage: bool = False


@dataclass
class Chunk:
    id: str
    text: str
    metadata: dict[str, Any]


@dataclass
class Evidence:
    chunk: Chunk
    score: float  # fused retrieval score
    rerank_score: float = 0.0  # 0..1


@dataclass
class ToolResult:
    tool: str
    data: dict[str, Any]
    data_as_of: str
    source: str
    is_mock: bool = False


@dataclass
class Answer:
    text: str
    citations: list[str] = field(default_factory=list)
    language: str = "en"


@dataclass
class Decision:
    action: Action
    reason: str  # reason code, e.g. OK, LOW_ASR_CONFIDENCE, NO_EVIDENCE


class ASRProvider(Protocol):
    name: str

    def transcribe(self, wav_path: str, language_hint: str | None = None) -> Transcript: ...


class Translator(Protocol):
    name: str

    def translate(self, text: str, src: str, tgt: str) -> str: ...


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: list[str], is_query: bool = False) -> list[list[float]]: ...


class Reranker(Protocol):
    name: str

    def score(self, query: str, passages: list[str]) -> list[float]: ...


class LLMClient(Protocol):
    name: str

    def generate(self, system: str, user: str, evidence: list[Evidence], language: str) -> str: ...


class TTSProvider(Protocol):
    name: str

    def synthesize(self, text: str, language: str, out_path: str) -> float:
        """Write audio to out_path (WAV) and return duration in seconds."""
        ...


class PriceTool(Protocol):
    def get_price(self, commodity: str, market: str | None, state: str | None) -> ToolResult | None: ...


class WeatherTool(Protocol):
    def get_weather(self, location: str) -> ToolResult | None: ...
