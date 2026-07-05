from google.api_core import exceptions as google_exceptions

from modules.aggregator import Aggregator
from modules.bias_analyzer import BiasResult
from modules.rag_engine import RAGEngine


class FakeResponse:
    def __init__(self, text):
        self.text = text


class FakeModel:
    model_name = "fake-model"

    def __init__(self, text=None, exc=None):
        self.text = text
        self.exc = exc

    def generate_content(self, *args, **kwargs):
        if self.exc:
            raise self.exc
        return FakeResponse(self.text)


def make_engine(fake_model):
    engine = RAGEngine()
    engine.ready = True
    engine.model = fake_model
    engine.fallback_model_names = []
    return engine


def test_quota_exceeded_returns_model_unavailable():
    engine = make_engine(
        FakeModel(exc=google_exceptions.ResourceExhausted("429 quota exceeded"))
    )

    result = engine.verify({"user": "test prompt"}, "ENGLISH")

    assert result["success"] is False
    assert result["status"] == "model_unavailable"
    assert result["error_code"] == "GEMINI_QUOTA_EXCEEDED"
    assert result["confidence"] is None
    assert result["verdict"] is None


def test_model_not_found_returns_model_unavailable():
    engine = make_engine(
        FakeModel(exc=google_exceptions.NotFound("model gemini-test not found"))
    )

    result = engine.verify({"user": "test prompt"}, "ENGLISH")

    assert result["success"] is False
    assert result["status"] == "model_unavailable"
    assert result["error_code"] == "GEMINI_MODEL_NOT_FOUND"
    assert result["confidence"] is None
    assert result["verdict"] is None


def test_no_evidence_can_still_return_normal_not_verified():
    engine = make_engine(
        FakeModel(
            text='{"verdict": "NOT VERIFIED", "confidence": 0.2, '
            '"reasoning": "No usable evidence or knowledge.", '
            '"citations": [], "recommendation": "Check trusted sources."}'
        )
    )

    result = engine.verify({"user": "NO WEB EVIDENCE RETRIEVED."}, "ENGLISH")

    assert result["success"] is True
    assert result["status"] == "ok"
    assert result["verdict"] == "NOT VERIFIED"
    assert result["confidence"] == 0.2


def test_parse_failure_with_valid_text_attempts_extraction():
    engine = make_engine(
        FakeModel(
            text='"verdict": "VERIFIED", "confidence": "0.88", '
            '"reasoning": "The text is malformed but usable."'
        )
    )

    result = engine.verify({"user": "test prompt"}, "ENGLISH")

    assert result["success"] is True
    assert result["status"] == "ok"
    assert result["verdict"] == "VERIFIED"
    assert result["confidence"] == 0.88
    assert result["reasoning"] == "The text is malformed but usable."


def test_aggregator_does_not_fabricate_verdict_when_rag_unavailable():
    rag_result = {
        "success": False,
        "status": "model_unavailable",
        "error_code": "GEMINI_QUOTA_EXCEEDED",
        "error_message": "AI verification is temporarily unavailable.",
        "verdict": None,
        "confidence": None,
        "reasoning": "AI verification is temporarily unavailable.",
        "citations": [],
        "recommendation": "Please retry later.",
    }
    bias = BiasResult(bias_score=0.1, flags=["emotional:test"], language_used="ENGLISH")

    result = Aggregator().compute_final(rag_result, bias, 0.82, "ENGLISH")

    assert result["status"] == "model_unavailable"
    assert result["ai_available"] is False
    assert result["verdict"] == "SYSTEM_UNAVAILABLE"
    assert result["confidence"] is None
    assert result["final_score"] is None
    assert result["breakdown"]["source_score"] == 0.82
    assert result["breakdown"]["bias_score"] == 0.1
