# Response handling for the RAG engine: result shapes, JSON repair/parsing,
# localized fallbacks, and Gemini error classification.

import json
import re
from dataclasses import asdict, dataclass

from google.api_core import exceptions as google_exceptions


@dataclass
class RAGResult:
    success: bool
    status: str
    error_code: str | None
    error_message: str | None
    verdict: str | None
    confidence: float | None
    reasoning: str | None
    citations: list[str]
    recommendation: str
    style: str | None = None
    style_notes: str = ""


# The model's own judgement of the claim's wording.
VALID_STYLES = {"NEUTRAL", "EMOTIVE", "SENSATIONAL"}


def clean_json_response(text: str) -> str:
    """Strip markdown fences / stray prose around Gemini's JSON."""
    text = text.strip()
    if text.startswith("```json"):
        text = text[7:]
    if text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    text = text.strip()

    # Keep only the outermost JSON object.
    start = text.find("{")
    end = text.rfind("}") + 1
    if start != -1 and end > start:
        text = text[start:end]

    # Remove trailing commas, the most common JSON-mode slip.
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    return text.strip()


def grab_string_field(field: str, text: str) -> str:
    """Pull a string field out of broken/truncated JSON.

    Tolerates escaped quotes and a missing closing quote (the usual state
    when the response was cut off mid-string by the token limit).
    """
    match = re.search(rf'"{field}"\s*:\s*"((?:[^"\\]|\\.)*)', text)
    if not match:
        return ""
    value = match.group(1)
    return value.replace('\\n', ' ').replace('\\"', '"').replace('\\\\', '\\').strip()


def default_reasoning(language: str) -> str:
    if language == "NEPALI":
        return (
            "मोडेलले यस निष्कर्षका लागि विस्तृत तर्क फिर्ता गरेन। "
            "तलका स्रोत र प्रमाणहरू हेरेर दाबीको मूल्याङ्कन गर्नुहोस्।"
        )
    return (
        "The model did not return detailed reasoning for this verdict. "
        "Review the cited sources and the evidence below to evaluate the claim."
    )


def default_recommendation(language: str) -> str:
    if language == "NEPALI":
        return "साझा गर्नु अघि उल्लेख गरिएका स्रोत र विश्वसनीय समाचार माध्यमबाट यो दाबी पुनः जाँच गर्नुहोस्।"
    return "Cross-check this claim against the cited sources and trusted news outlets before sharing it."


def success_result(result: dict, language: str = "ENGLISH") -> dict:
    """Sanitize a parsed Gemini JSON object into the final result dict.

    Every field is coerced/clamped, and reasoning/recommendation are never
    left empty — language-aware defaults fill the gaps.
    """
    citations = result.get("citations", [])
    if not isinstance(citations, list):
        citations = []
    citations = [str(item).strip() for item in citations if str(item).strip()]

    try:
        confidence = float(result.get("confidence", 0.5))
    except (TypeError, ValueError):
        confidence = 0.5
    confidence = max(0.0, min(confidence, 1.0))

    reasoning = str(result.get("reasoning") or "").strip()
    recommendation = str(result.get("recommendation") or "").strip()

    style = str(result.get("style") or "").strip().upper()
    if style not in VALID_STYLES:
        style = None

    return asdict(
        RAGResult(
            success=True,
            status="ok",
            error_code=None,
            error_message=None,
            verdict=str(result.get("verdict", "UNCERTAIN")).strip().upper(),
            confidence=confidence,
            reasoning=reasoning or default_reasoning(language),
            citations=citations,
            recommendation=recommendation or default_recommendation(language),
            style=style,
            style_notes=str(result.get("style_notes") or "").strip(),
        )
    )


def extract_partial_result(text: str, language: str) -> dict | None:
    """Salvage what we can from JSON that failed to parse (e.g. truncated)."""
    verdict_match = re.search(r'"verdict"\s*:\s*"([^"]+)"', text)
    if not verdict_match:
        return None

    conf_match = re.search(r'"confidence"\s*:\s*"?([0-9.]+)"?', text)
    citations: list[str] = []
    citations_match = re.search(r'"citations"\s*:\s*\[(.*?)(?:\]|$)', text, re.S)
    if citations_match:
        citations = [
            fragment.replace('\\"', '"')
            for fragment in re.findall(r'"((?:[^"\\]|\\.)+)"', citations_match.group(1))
        ]

    return success_result(
        {
            "verdict": verdict_match.group(1),
            "confidence": float(conf_match.group(1)) if conf_match else 0.5,
            "reasoning": grab_string_field("reasoning", text),
            "citations": citations,
            "recommendation": grab_string_field("recommendation", text),
            "style": grab_string_field("style", text),
            "style_notes": grab_string_field("style_notes", text),
        },
        language,
    )


def parse_response_text(text: str, language: str) -> dict:
    """Full parse path: clean → json.loads → sanitized result.

    Raises json.JSONDecodeError when the payload is unusable — callers then
    try extract_partial_result before giving up.
    """
    cleaned = clean_json_response(text)
    return success_result(json.loads(cleaned), language)


def classify_exception(exc: Exception) -> str:
    """Map SDK/network exceptions onto stable error codes for the UI."""
    message = str(exc).lower()

    if isinstance(exc, google_exceptions.NotFound) or "not found" in message:
        return "GEMINI_MODEL_NOT_FOUND"

    if isinstance(exc, google_exceptions.ResourceExhausted):
        return "GEMINI_QUOTA_EXCEEDED" if "quota" in message else "GEMINI_RATE_LIMITED"

    if "429" in message or "too many requests" in message:
        return "GEMINI_QUOTA_EXCEEDED" if "quota" in message else "GEMINI_RATE_LIMITED"

    if isinstance(exc, google_exceptions.ServiceUnavailable) or "503" in message:
        return "GEMINI_SERVICE_UNAVAILABLE"

    return "GEMINI_UNKNOWN_ERROR"
