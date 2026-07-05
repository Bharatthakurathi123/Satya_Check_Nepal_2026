from modules.rag_engine import RAGEngine
from modules.context_builder import ContextBuilder
from modules.bias_analyzer import BiasAnalyzer

engine = RAGEngine()
builder = ContextBuilder()
analyzer = BiasAnalyzer()

SAMPLE_EVIDENCE = [
    {
        "source": "wikipedia.org",
        "url": "https://en.wikipedia.org/wiki/Kathmandu",
        "title": "Kathmandu - Wikipedia",
        "content": "Kathmandu is the capital and largest city of Nepal.",
        "language": "EN"
    }
]

def test_engine_initializes():
    assert engine is not None
    print(f"Engine ready: {engine.ready}")

def test_fallback_english():
    result = engine.fallback("ENGLISH")
    assert result["verdict"] == "UNCERTAIN"
    assert "confidence" in result
    assert "reasoning" in result

def test_fallback_nepali():
    result = engine.fallback("NEPALI")
    assert result["verdict"] == "अनिश्चित"

def test_verify_english_claim():
    bias = analyzer.analyze("The capital of Nepal is Kathmandu", "ENGLISH")
    prompt = builder.build_prompt(
        "The capital of Nepal is Kathmandu",
        "ENGLISH",
        SAMPLE_EVIDENCE,
        bias,
        0.84
    )
    result = engine.verify(prompt, "ENGLISH")
    assert "verdict" in result
    assert "confidence" in result
    assert "reasoning" in result
    assert "citations" in result
    print(f"\nVerdict: {result['verdict']}")
    print(f"Confidence: {result['confidence']}")
    print(f"Reasoning: {result['reasoning'][:100]}")

def test_verify_nepali_claim():
    bias = analyzer.analyze("नेपालको राजधानी काठमाडौं हो", "NEPALI")
    prompt = builder.build_prompt(
        "नेपालको राजधानी काठमाडौं हो",
        "NEPALI",
        SAMPLE_EVIDENCE,
        bias,
        0.84
    )
    result = engine.verify(prompt, "NEPALI")
    assert "verdict" in result
    assert "confidence" in result
    print(f"\nNepali Verdict: {result['verdict']}")
    print(f"Nepali Reasoning: {result['reasoning'][:100]}")

def test_verify_returns_dict_on_bad_input():
    result = engine.verify({"system": "", "user": ""}, "ENGLISH")
    assert isinstance(result, dict)
    assert "verdict" in result
