from modules.bias_analyzer import BiasAnalyzer, BiasResult
from modules.context_builder import ContextBuilder

builder = ContextBuilder()
analyzer = BiasAnalyzer()

SAMPLE_EVIDENCE = [
    {
        "source": "reuters.com",
        "url": "https://reuters.com/article/1",
        "title": "Nepal Capital Confirmed",
        "content": "Kathmandu is the capital of Nepal.",
        "language": "EN"
    }
]

def test_returns_dict_with_keys():
    bias = analyzer.analyze("The capital of Nepal is Kathmandu", "ENGLISH")
    prompt = builder.build_prompt(
        "The capital of Nepal is Kathmandu",
        "ENGLISH",
        SAMPLE_EVIDENCE,
        bias,
        0.95
    )
    assert "system" in prompt
    assert "user" in prompt

def test_system_contains_language_rule():
    bias = analyzer.analyze("test", "ENGLISH")
    prompt = builder.build_prompt("test", "ENGLISH", SAMPLE_EVIDENCE, bias, 0.5)
    assert "ENGLISH" in prompt["system"]
    assert "respond in English" in prompt["system"]

def test_user_contains_claim():
    bias = analyzer.analyze("The capital of Nepal is Kathmandu", "ENGLISH")
    prompt = builder.build_prompt(
        "The capital of Nepal is Kathmandu",
        "ENGLISH",
        SAMPLE_EVIDENCE,
        bias,
        0.95
    )
    assert "The capital of Nepal is Kathmandu" in prompt["user"]

def test_user_contains_evidence():
    bias = analyzer.analyze("test", "ENGLISH")
    prompt = builder.build_prompt("test", "ENGLISH", SAMPLE_EVIDENCE, bias, 0.5)
    assert "reuters.com" in prompt["user"]
    assert "Nepal Capital Confirmed" in prompt["user"]

def test_nepali_system_prompt():
    bias = analyzer.analyze("नेपालको राजधानी काठमाडौं हो", "NEPALI")
    prompt = builder.build_prompt(
        "नेपालको राजधानी काठमाडौं हो",
        "NEPALI",
        SAMPLE_EVIDENCE,
        bias,
        0.88
    )
    assert "NEPALI" in prompt["system"]
    assert "respond entirely in Nepali" in prompt["system"]
    assert "TODAY'S DATE" in prompt["system"]
