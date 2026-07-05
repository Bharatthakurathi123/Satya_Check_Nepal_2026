from modules.bias_analyzer import BiasAnalyzer
analyzer = BiasAnalyzer()

def test_clean_english():
    result = analyzer.analyze("The capital of Nepal is Kathmandu", "ENGLISH")
    assert result.bias_score == 0.0
    assert result.flags == []
    assert result.language_used == "ENGLISH"

def test_emotional_english():
    result = analyzer.analyze("shocking conspiracy exposed by insiders", "ENGLISH")
    assert result.bias_score > 0.0
    assert len(result.flags) > 0
    print(f"Flags: {result.flags}, Score: {result.bias_score}")

def test_vague_english():
    result = analyzer.analyze("sources say reportedly it is claimed", "ENGLISH")
    assert result.bias_score > 0.0
    print(f"Flags: {result.flags}, Score: {result.bias_score}")

def test_clean_nepali():
    result = analyzer.analyze("नेपालको राजधानी काठमाडौं हो", "NEPALI")
    assert result.bias_score == 0.0
    assert result.language_used == "NEPALI"

def test_emotional_nepali():
    result = analyzer.analyze("यो भयावह खतरनाक षड्यन्त्र हो", "NEPALI")
    assert result.bias_score > 0.0
    print(f"Flags: {result.flags}, Score: {result.bias_score}")

def test_score_capped_at_1():
    result = analyzer.analyze(
        "shocking explosive bombshell outrageous conspiracy exposed cover-up sources say reportedly it is claimed",
        "ENGLISH"
    )
    assert result.bias_score <= 1.0
