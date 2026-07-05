from modules.bias_analyzer import BiasAnalyzer


analyzer = BiasAnalyzer()


def test_method_used():
    result = analyzer.analyze("test claim", "ENGLISH")
    print(f"Method: {result.method}")
    assert result.method in ["TF-IDF+LR", "rule-based", "rule-based-fallback"]


def test_clean_english():
    result = analyzer.analyze("The capital of Nepal is Kathmandu", "ENGLISH")
    print(f"Clean English: score={result.bias_score}, method={result.method}")
    assert result.bias_score < 0.5


def test_biased_english():
    result = analyzer.analyze("shocking conspiracy exposed by insiders", "ENGLISH")
    print(f"Biased English: score={result.bias_score}, method={result.method}")
    assert result.bias_score > 0.0


def test_clean_nepali():
    result = analyzer.analyze("नेपालको राजधानी काठमाडौं हो", "NEPALI")
    print(f"Clean Nepali: score={result.bias_score}, method={result.method}")
    assert result.bias_score < 0.5


def test_biased_nepali():
    result = analyzer.analyze("यो भयावह षड्यन्त्र सबैले जान्नुपर्छ", "NEPALI")
    print(f"Biased Nepali: score={result.bias_score}, method={result.method}")
    assert result.bias_score > 0.0
