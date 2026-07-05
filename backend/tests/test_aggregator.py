from modules.aggregator import Aggregator
from modules.bias_analyzer import BiasAnalyzer, BiasResult

aggregator = Aggregator()

def make_bias(score=0.0, flags=[], language="ENGLISH"):
    return BiasResult(bias_score=score, flags=flags, language_used=language)

def test_basic_compute():
    rag = {"verdict": "VERIFIED", "confidence": 0.9,
           "reasoning": "test", "citations": [], "recommendation": "ok"}
    result = aggregator.compute_final(rag, make_bias(0.0), 0.95, "ENGLISH")
    assert result["verdict"] == "VERIFIED"
    assert 0.0 < result["final_score"] <= 1.0
    print(f"Final score: {result['final_score']}")

def test_nepali_verdict_localized():
    rag = {"verdict": "VERIFIED", "confidence": 0.9,
           "reasoning": "test", "citations": [], "recommendation": "ok"}
    result = aggregator.compute_final(rag, make_bias(0.0), 0.95, "NEPALI")
    assert result["verdict"] == "प्रमाणित"

def test_uncertain_verdict():
    rag = {"verdict": "UNCERTAIN", "confidence": 0.3,
           "reasoning": "test", "citations": [], "recommendation": "ok"}
    result = aggregator.compute_final(rag, make_bias(0.5), 0.4, "ENGLISH")
    assert result["verdict"] == "UNCERTAIN"

def test_breakdown_present():
    rag = {"verdict": "LIKELY TRUE", "confidence": 0.7,
           "reasoning": "test", "citations": [], "recommendation": "ok"}
    result = aggregator.compute_final(rag, make_bias(0.1, ["emotional:shocking"]), 0.8, "ENGLISH")
    assert "breakdown" in result
    assert "bias_score" in result["breakdown"]
    assert "source_score" in result["breakdown"]
    assert result["breakdown"]["bias_flags"] == ["emotional:shocking"]

def test_score_formula():
    rag = {"verdict": "VERIFIED", "confidence": 1.0,
           "reasoning": "test", "citations": [], "recommendation": "ok"}
    result = aggregator.compute_final(rag, make_bias(0.0), 1.0, "ENGLISH")
    assert result["final_score"] == 1.0
