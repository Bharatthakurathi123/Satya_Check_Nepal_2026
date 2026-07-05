# Page-level analysis: brand impersonation, credential capture, deep summary.

from typing import Any
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from .constants import KNOWN_BRANDS, SENSITIVE_FIELD_PATTERNS, URGENCY_PATTERNS
from .domains import is_free_host, registered_domain_of
from .url_analysis import analyze_url


def analyze_brand(soup: BeautifulSoup | None, normalized_url: str, hostname: str) -> dict[str, Any]:
    """Does the page talk about / use assets of a brand it doesn't belong to?"""
    if not soup:
        return {'referenced_brands': [], 'mismatched_brands': [], 'brand_asset_links': [], 'signals': []}

    registered_domain = registered_domain_of(hostname)
    title = soup.title.get_text(' ', strip=True) if soup.title else ''
    visible_text = soup.get_text(' ', strip=True)
    html_sample = f'{title} {visible_text[:5000]}'.lower()
    referenced_brands = []
    mismatched_brands = []
    brand_asset_links = []

    for brand, legitimate_domains in KNOWN_BRANDS.items():
        compact_brand = brand.replace(' ', '')
        mentions_brand = brand in html_sample or compact_brand in html_sample
        if mentions_brand:
            referenced_brands.append(brand)
            if registered_domain not in legitimate_domains and not any(
                registered_domain.endswith(f'.{domain}') for domain in legitimate_domains
            ):
                mismatched_brands.append(brand)

    # Single pass over assets against the union of brand domains (a per-brand
    # inner loop would rescan every tag 15x and append duplicates).
    all_brand_domains = {domain for domains in KNOWN_BRANDS.values() for domain in domains}
    seen_sources = set()
    for tag in soup.find_all(['img', 'script'], src=True) + soup.find_all('link', href=True):
        source = tag.get('src') or tag.get('href') or ''
        if not source or source in seen_sources:
            continue
        seen_sources.add(source)
        source_host = urlsplit(urljoin(normalized_url, source)).hostname or ''
        source_registered = registered_domain_of(source_host.lower())
        if source_registered in all_brand_domains and registered_domain != source_registered:
            brand_asset_links.append(source)

    signals = []
    if mismatched_brands:
        signals.append(
            f'Page references known brand(s) from an unrelated domain: {", ".join(sorted(set(mismatched_brands)))}.'
        )
    # Loading brand assets is only meaningful evidence alongside impersonation.
    if brand_asset_links and mismatched_brands:
        signals.append('Page loads brand assets from a legitimate brand domain while hosted elsewhere.')

    return {
        'title': title,
        'referenced_brands': sorted(set(referenced_brands)),
        'mismatched_brands': sorted(set(mismatched_brands)),
        'brand_asset_links': brand_asset_links[:10],
        'signals': signals,
    }


def analyze_content(soup: BeautifulSoup | None, normalized_url: str, hostname: str) -> dict[str, Any]:
    """Credential forms, obfuscation, urgency language, structure oddities."""
    if not soup:
        return {'signals': [], 'credential_form_count': 0, 'password_input_count': 0, 'sensitive_field_count': 0}

    html = str(soup).lower()
    visible_text = soup.get_text(' ', strip=True).lower()
    forms = soup.find_all('form')
    password_inputs = soup.find_all('input', {'type': lambda value: value and value.lower() == 'password'})
    hidden_inputs = soup.find_all('input', {'type': lambda value: value and value.lower() == 'hidden'})
    sensitive_fields = []
    cross_domain_forms = 0
    empty_action_forms = 0
    registered_domain = registered_domain_of(hostname)

    for form in forms:
        action = (form.get('action') or '').strip()
        if not action:
            empty_action_forms += 1
        action_host = urlsplit(urljoin(normalized_url, action)).hostname or ''
        action_registered = registered_domain_of(action_host.lower())
        if action and action_registered and action_registered != registered_domain:
            cross_domain_forms += 1

        for field in form.find_all(['input', 'textarea']):
            descriptor = ' '.join(
                str(field.get(attribute, '')).lower()
                for attribute in ('type', 'name', 'id', 'placeholder', 'autocomplete', 'aria-label')
            )
            if any(pattern in descriptor for pattern in SENSITIVE_FIELD_PATTERNS):
                sensitive_fields.append(descriptor[:80])

    obfuscation_hits = sum(html.count(token) for token in ('eval(', 'atob(', 'unescape(', 'fromcharcode', '\\x', '%u00'))
    # 'return false' alone appears in scripts on virtually every site —
    # require inspection-blocking specific patterns.
    blocker_hits = sum(token in html for token in ('contextmenu', 'keycode == 123', 'keycode===123', 'event.keycode == 123'))
    urgency_hits = [pattern for pattern in URGENCY_PATTERNS if pattern in visible_text]
    security_badges = [
        pattern
        for pattern in ('norton', 'mcafee', 'ssl secure', 'trustedsite', 'secured by')
        if pattern in visible_text or pattern in html
    ]
    seed_phrase_hits = [
        pattern
        for pattern in ('seed phrase', 'recovery phrase', 'private key', 'mnemonic')
        if pattern in visible_text
    ]
    links = [tag for tag in soup.find_all('a', href=True) if not str(tag.get('href', '')).startswith(('#', 'javascript:'))]
    nav_count = len(soup.find_all(['nav', 'header']))
    footer_count = len(soup.find_all('footer'))

    signals = []
    if password_inputs:
        signals.append('Page contains password input fields.')
    if cross_domain_forms:
        signals.append('Form submits data to a different registered domain.')
    if empty_action_forms and password_inputs:
        signals.append('Credential form has an empty or hidden submission target.')
    if len(hidden_inputs) >= 5:
        signals.append('Page contains many hidden form fields.')
    if obfuscation_hits:
        signals.append('JavaScript obfuscation patterns detected.')
    if blocker_hits:
        signals.append('Page tries to block browser inspection or right-click behavior.')
    if urgency_hits:
        signals.append(f'Urgency or account-threat language detected: {", ".join(urgency_hits[:3])}.')
    if security_badges:
        signals.append(f'Security badge language detected: {", ".join(security_badges[:3])}.')
    if seed_phrase_hits:
        signals.append('Page asks for seed phrases, recovery phrases, or private keys.')
    if password_inputs and nav_count == 0 and footer_count == 0 and len(links) < 3:
        signals.append('Login-style page has little normal navigation or footer structure.')

    return {
        'form_count': len(forms),
        'credential_form_count': sum(1 for form in forms if form.find('input', {'type': 'password'})),
        'password_input_count': len(password_inputs),
        'hidden_field_count': len(hidden_inputs),
        'sensitive_field_count': len(sensitive_fields),
        'cross_domain_form_count': cross_domain_forms,
        'empty_action_form_count': empty_action_forms,
        'javascript_obfuscation_hits': obfuscation_hits,
        'browser_blocker_hits': blocker_hits,
        'urgency_hits': urgency_hits,
        'security_badge_hits': security_badges,
        'seed_phrase_hits': seed_phrase_hits,
        'navigation_count': nav_count,
        'footer_count': footer_count,
        'link_count': len(links),
        'signals': signals,
    }


def build_deep_analysis(
    normalized_url: str,
    hostname: str,
    soup: BeautifulSoup | None,
    redirects: list[str],
    fetch_metrics: dict[str, Any],
    on_event=None,
) -> dict[str, Any]:
    """Run all category analyses and bundle them for scoring + the UI."""
    url_analysis = analyze_url(normalized_url, hostname, redirects)
    if on_event:
        on_event('analysis_category', category='url', signals=url_analysis.get('signals', []))

    brand_analysis = analyze_brand(soup, normalized_url, hostname)
    if on_event:
        on_event('analysis_category', category='brand', signals=brand_analysis.get('signals', []))

    content_analysis = analyze_content(soup, normalized_url, hostname)
    if on_event:
        on_event('analysis_category', category='content', signals=content_analysis.get('signals', []))

    ssl_analysis = fetch_metrics.get('ssl') or {}
    hosting_signals = []
    if is_free_host(hostname):
        hosting_signals.append('Site is hosted on a free app/page hosting domain often abused in phishing.')
    if ssl_analysis.get('verification_failed'):
        hosting_signals.append('TLS certificate failed verification (name mismatch, expired, or untrusted issuer).')
    # A young certificate only matters on long-validity certs. Let's Encrypt,
    # Google Trust Services, etc. issue ~90-day certs that auto-renew every
    # ~60 days, so "issued recently" is routine for a huge share of the
    # legitimate web and must not be flagged on its own.
    issued_days_ago = ssl_analysis.get('issued_days_ago')
    validity_days = ssl_analysis.get('validity_days')
    if (
        issued_days_ago is not None
        and issued_days_ago < 30
        and validity_days is not None
        and validity_days > 100
    ):
        hosting_signals.append('Long-validity TLS certificate was issued within the last 30 days.')
    if on_event:
        on_event('analysis_category', category='hosting', signals=hosting_signals)

    categories = {
        'url_domain': url_analysis,
        'brand_impersonation': brand_analysis,
        'page_content': content_analysis,
        'ssl': {**ssl_analysis, 'signals': hosting_signals},
    }
    all_signals: list[str] = []
    for category in categories.values():
        all_signals.extend(category.get('signals', []))

    return {
        'categories': categories,
        'signals_by_category': {name: value.get('signals', []) for name, value in categories.items()},
        'all_signals': all_signals,
    }
