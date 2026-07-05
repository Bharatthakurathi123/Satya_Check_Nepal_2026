# Pydantic request/response shapes for the public API.

from typing import Any

from pydantic import BaseModel, Field


class VerifyRequest(BaseModel):
    # Outer cap rejects oversized payloads early; the route enforces the 5–1000 rule.
    claim: str = Field(max_length=5000)


class EvidenceItem(BaseModel):
    source: str
    url: str
    title: str
    snippet: str
    language: str


class VerifyResponse(BaseModel):
    id: int | None = None  # DB row id (set when persisted), used to attach feedback
    status: str
    error_code: str | None
    error_message: str | None
    ai_available: bool
    claim: str
    detected_language: str
    verdict: str | None
    final_score: float | None
    confidence: float | None
    reasoning: str | None
    citations: list[str]
    recommendation: str
    breakdown: dict[str, Any]
    evidence_used: list[EvidenceItem]
    processing_ms: int


class PhishingRequest(BaseModel):
    url: str = Field(max_length=4096)


class PhishingResponse(BaseModel):
    id: int | None = None  # DB row id (set when persisted), used to attach feedback
    status: str
    error_code: str | None
    error_message: str | None
    url: str
    normalized_url: str
    domain: str | None
    model_name: str | None
    model_label: str | None
    page_fetch_status: str
    verdict: str
    risk_score: float
    confidence: float
    class_probabilities: dict[str, float]
    signal_probability: float
    final_probability: float
    reasoning: str
    recommendation: str
    signals: list[str]
    feature_values: dict[str, int]
    fetch_metrics: dict[str, Any]
    analysis: dict[str, Any]
    breakdown: dict[str, Any]
    processing_ms: int
