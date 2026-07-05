# Rule-based risk scoring and the final ML/rule blend.

from typing import Any
from urllib.parse import urlsplit

from .constants import KNOWN_BRANDS, SUSPICIOUS_TLDS
from .domains import is_free_host


def contains_brand_mismatch(title: str, hostname: str) -> bool:
    """A known brand in the page title while hosted on an unrelated domain.

    Known brands only — a generic word like 'bank' in a title is far too
    common on legitimate sites to count as impersonation evidence.
    """
    title = title.lower()
    hostname = hostname.lower()
    for brand in KNOWN_BRANDS:
        if brand in title and brand.replace(' ', '') not in hostname:
            return True
    return False


def signal_probability(feature_values: dict[str, int], context: dict[str, Any]) -> float:
    """Accumulate rule-signal weights into one probability-like score.

    Weights are hand-tuned: strong direct evidence (seed-phrase capture,
    cross-domain credential forms, brand impersonation) outweighs structural
    hints (long URL, hyphens). Capped at 0.99.
    """
    score = 0.05  # base prior — nothing is ever a perfect 0
    hostname = (context.get('domain') or '').lower()
    fetch_metrics = context.get('fetch_metrics') or {}
    analysis = context.get('analysis') or {}
    categories = analysis.get('categories') or {}
    url_analysis = categories.get('url_domain') or {}
    brand_analysis = categories.get('brand_impersonation') or {}
    content_analysis = categories.get('page_content') or {}
    ssl_analysis = categories.get('ssl') or {}
    title = str(fetch_metrics.get('title') or '')
    final_url = str(fetch_metrics.get('final_url') or context.get('normalized_url') or '')
    path_segments = [segment for segment in urlsplit(final_url).path.split('/') if segment]

    # --- hosting & feature-level hints -----------------------------------
    if is_free_host(hostname):
        score += 0.32
    if feature_values.get('UsingIP') < 0:
        score += 0.20
    if feature_values.get('ShortURL') < 0:
        score += 0.15
    if feature_values.get('SubDomains', 1) < 0:
        score += 0.12
    if feature_values.get('LongURL') < 0:
        score += 0.10
    if feature_values.get('PrefixSuffix-') < 0:
        score += 0.08
    if feature_values.get('IframeRedirection') < 0:
        score += 0.18
    if feature_values.get('WebsiteForwarding') < 0:
        score += 0.10
    if feature_values.get('GoogleIndex') < 0:
        score += 0.08
    if feature_values.get('StatusBarCust') < 0 or feature_values.get('DisableRightClick') < 0:
        score += 0.06

    # --- fetch-level observations ----------------------------------------
    if fetch_metrics.get('http_status') not in (None, 200):
        score += 0.10
    if (fetch_metrics.get('content_length') or 0) < 600:
        score += 0.08
    if fetch_metrics.get('iframe_count', 0) > 3:
        score += 0.10
    if contains_brand_mismatch(title, hostname):
        score += 0.20
    if len(path_segments) >= 3:
        score += 0.08

    # --- URL dissection ----------------------------------------------------
    if url_analysis.get('tld') in SUSPICIOUS_TLDS:
        score += 0.12
    if url_analysis.get('lookalike_brands'):
        # A registered domain that mimics a known brand (esp. a payment/bank
        # site) is one of the strongest phishing signals — legit sites don't
        # typosquat themselves.
        score += 0.45
    if url_analysis.get('subdomain_keywords'):
        score += min(0.08 + 0.04 * len(url_analysis.get('subdomain_keywords', [])), 0.20)
    if url_analysis.get('random_subdomain_tokens'):
        score += 0.22
    if url_analysis.get('random_path_segments'):
        score += 0.14
    if url_analysis.get('subdomain_entropy', 0) >= 3.5 and url_analysis.get('subdomain_count', 0) > 0:
        score += 0.14
    # Free hosting + throwaway deployment artifacts is the classic kit pattern.
    if is_free_host(hostname) and (
        url_analysis.get('random_subdomain_tokens')
        or url_analysis.get('random_path_segments')
        or len(url_analysis.get('subdomain_keywords', [])) >= 2
    ):
        score += 0.24
    if url_analysis.get('encoded_character_count', 0) >= 4:
        score += 0.08

    # --- brand impersonation ----------------------------------------------
    if brand_analysis.get('mismatched_brands'):
        # A brand merely mentioned in body text (footer social links etc.)
        # is weak; impersonation in the page title or alongside credential
        # capture is the real pattern.
        if content_analysis.get('password_input_count', 0) > 0 or contains_brand_mismatch(title, hostname):
            score += 0.28
        else:
            score += 0.08
    if brand_analysis.get('brand_asset_links') and (
        brand_analysis.get('mismatched_brands') or content_analysis.get('password_input_count', 0) > 0
    ):
        # Brand assets from a legit domain only matter alongside
        # impersonation or credential capture — embedding Google CSE,
        # maps, or social widgets is normal on legitimate sites.
        score += 0.14

    # --- credential capture & page behaviour -------------------------------
    if content_analysis.get('password_input_count', 0) > 0:
        score += 0.16
    if content_analysis.get('cross_domain_form_count', 0) > 0:
        score += 0.25
    if content_analysis.get('sensitive_field_count', 0) >= 2:
        score += 0.18
    if content_analysis.get('seed_phrase_hits'):
        score += 0.45
    if content_analysis.get('urgency_hits'):
        score += 0.10
    if content_analysis.get('javascript_obfuscation_hits', 0) > 0:
        score += 0.12
    if content_analysis.get('browser_blocker_hits', 0) > 0:
        score += 0.08

    # --- TLS certificate ----------------------------------------------------
    if ssl_analysis.get('verification_failed'):
        score += 0.30
    ssl_issued = ssl_analysis.get('issued_days_ago')
    ssl_validity = ssl_analysis.get('validity_days')
    # Young cert on a LONG-validity certificate only — routine 90-day
    # auto-renewals (Let's Encrypt etc.) must not count.
    if ssl_issued is not None and ssl_issued < 30 and ssl_validity is not None and ssl_validity > 100:
        score += 0.08

    return round(min(score, 0.99), 4)


def resolve_final_probability(phishing_probability: float, signal_probability_value: float) -> float:
    """Blend the ML probability with the rule score into the final risk."""
    if signal_probability_value > 0.5 and phishing_probability < 0.3:
        # Rules see clear danger the model missed — trust the rules.
        final = max(signal_probability_value, signal_probability_value * 0.85 + phishing_probability * 0.15)
    elif phishing_probability > 0.7 and signal_probability_value < 0.4:
        # Model is convinced but rules are quiet — damp slightly.
        final = max(phishing_probability * 0.7 + signal_probability_value * 0.3, phishing_probability * 0.85)
    elif signal_probability_value <= 0.15 and phishing_probability < 0.7:
        # Rule engine found essentially nothing and the model is not
        # strongly convinced — blend instead of trusting a jumpy mid-range
        # model probability outright, so clean sites are not flagged on
        # model noise alone.
        final = phishing_probability * 0.55 + signal_probability_value * 0.45
    else:
        final = max(
            phishing_probability,
            signal_probability_value,
            phishing_probability * 0.5 + signal_probability_value * 0.5,
        )
    return round(min(final, 0.99), 4)
