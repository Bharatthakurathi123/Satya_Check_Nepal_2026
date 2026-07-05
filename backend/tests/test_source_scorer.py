from modules.source_scorer import SourceScorer
scorer = SourceScorer()

def test_known_nepali_domain():
    score = scorer.score_url("https://ekantipur.com/article/123")
    assert score == 0.88, f"Got {score}"

def test_known_international_domain():
    score = scorer.score_url("https://reuters.com/story/abc")
    assert score == 0.95, f"Got {score}"

def test_gov_np_fallback():
    score = scorer.score_url("https://unknown.gov.np/page")
    assert score == 0.92, f"Got {score}"

def test_unknown_com_fallback():
    score = scorer.score_url("https://randomsite.com/page")
    assert score == 0.42, f"Got {score}"

def test_empty_list():
    score = scorer.score_evidence_list([])
    assert score == 0.0

def test_evidence_list_scoring():
    items = [
        {"url": "https://reuters.com/a"},
        {"url": "https://ekantipur.com/b"}
    ]
    score = scorer.score_evidence_list(items)
    assert 0.0 < score <= 1.0
