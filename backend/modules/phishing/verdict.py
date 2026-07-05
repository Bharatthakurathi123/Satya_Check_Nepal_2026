# Prediction shape, risk-band verdicts, and the trusted-domain short-circuit.

from dataclasses import dataclass
from typing import Any

from .constants import MODEL_LABEL_MAP


@dataclass
class PhishingPrediction:
    verdict: str
    probability: float
    risk_score: float
    confidence: float
    class_probabilities: dict[str, float]
    signal_probability: float
    final_probability: float
    reasoning: str
    recommendation: str
    signals: list[str]
    feature_values: dict[str, int]
    normalized_url: str
    domain: str | None
    model_name: str
    model_label: str
    page_fetch_status: str
    fetch_metrics: dict[str, Any]
    analysis: dict[str, Any]


def verdict_for(final_probability: float) -> tuple[str, str]:
    """Map the final risk probability onto a verdict band + advice."""
    if final_probability >= 0.8:
        return 'PHISHING', 'Do not trust this site. Verify the domain directly and avoid entering credentials.'
    if final_probability >= 0.6:
        return 'LIKELY_PHISHING', 'Treat this site as dangerous unless you can independently verify ownership and intent.'
    if final_probability >= 0.45:
        return 'SUSPICIOUS', 'Proceed carefully. Review the domain, certificate, and sender details before trusting it.'
    if final_probability >= 0.25:
        return 'LOW_RISK', 'Some weak risk indicators are present. Verify the URL context before entering sensitive data.'
    return 'SAFE', 'The model did not find strong phishing indicators, but continue normal browser checks.'


def build_trusted_prediction(
    normalized_url: str,
    domain: str,
    registered_domain: str,
    model_name: str,
    feature_columns: list[str],
) -> PhishingPrediction:
    """Short-circuit SAFE verdict for exact canonical trusted domains."""
    signals = [f'Exact canonical trusted domain allowlist match: {registered_domain}.']
    analysis = {
        'trusted_domain': True,
        'categories': {
            'url_domain': {
                'registered_domain': registered_domain,
                'lookalike_brands': [],
                'signals': signals,
            },
            'brand_impersonation': {'signals': []},
            'page_content': {'signals': []},
            'ssl': {'signals': []},
        },
        'signals_by_category': {
            'url_domain': signals,
            'brand_impersonation': [],
            'page_content': [],
            'ssl': [],
        },
        'all_signals': signals,
    }
    return PhishingPrediction(
        verdict='SAFE',
        probability=0.02,
        risk_score=5.0,
        confidence=0.95,
        reasoning=f'{signals[0]} Final score: 0.05.',
        recommendation='This is a canonical trusted domain. Continue normal browser checks for the exact URL and login context.',
        signals=signals,
        feature_values={column: 1 for column in feature_columns},
        normalized_url=normalized_url,
        domain=domain,
        model_name=model_name,
        model_label=MODEL_LABEL_MAP.get(model_name, model_name.replace('_', ' ').title()),
        page_fetch_status='trusted_allowlist',
        class_probabilities={'-1': 0.02, '1': 0.98},
        signal_probability=0.05,
        final_probability=0.05,
        fetch_metrics={
            'http_status': None,
            'redirect_count': 0,
            'final_url': normalized_url,
            'content_length': None,
            'title': '',
            'trusted_allowlist': True,
        },
        analysis=analysis,
    )
