# Turns a URL (and its fetched page) into the 30 model features + signals.

import re
from typing import Any
from urllib.parse import urlsplit

from .constants import SHORTENER_DOMAINS
from .content_analysis import build_deep_analysis
from .domains import hostname_not_in_src, is_benign_embed, is_ip_address, normalize_url, registered_domain_of
from .net import fetch_page


def extract_features(url: str, on_event=None) -> tuple[dict[str, int], dict[str, Any]]:
    """Fetch + analyse a URL, returning (feature_values, context).

    Feature semantics follow the training dataset: 1 = legitimate-looking,
    -1 = phishing-looking, 0 = unknown/unavailable.
    """
    normalized_url, domain, hostname = normalize_url(url)
    if not normalized_url or not domain:
        raise ValueError('Please enter a valid website URL.')

    parsed = urlsplit(normalized_url)
    registered_domain = registered_domain_of(hostname)
    fetched_url, soup, redirects, fetch_ok, fetch_status, fetch_metrics = fetch_page(normalized_url)
    if on_event:
        on_event(
            'page_fetched',
            fetch_ok=fetch_ok,
            fetch_status=fetch_status,
            redirect_count=len(redirects),
            fetch_metrics=fetch_metrics,
        )

    # Analyse whatever URL the fetch actually landed on (after redirects).
    analysis_url = fetched_url or normalized_url
    analysis_hostname = (urlsplit(analysis_url).hostname or hostname).lower()
    deep_analysis = build_deep_analysis(analysis_url, analysis_hostname, soup, redirects, fetch_metrics, on_event)
    page_source = (soup.get_text(' ', strip=True) if soup else '').lower()
    html = soup.prettify().lower() if soup else ''

    url_length = len(normalized_url)
    subdomains = [part for part in hostname.split('.') if part]
    subdomain_count = max(len(subdomains) - 2, 0)
    has_ip = is_ip_address(hostname)
    # Exact registered-domain match — substring matching flagged every
    # '…t.com' domain ('t.co' in 'kathmandupost.com') as a shortener.
    uses_shortener = registered_domain in SHORTENER_DOMAINS
    # Only flag email if visible in page text, not in HTML attributes.
    has_email = bool(re.search(r'[\w\.-]+@[\w\.-]+\.[a-z]{2,}', page_source)) if soup else False
    has_favicon = bool(fetch_metrics.get('favicon_found'))
    # Actual hops taken (redirects list = history + final URL when fetched).
    redirect_hops = max(len([item for item in redirects if item]) - 1, 0) if fetch_ok else 0
    # '//' inside path/query (beyond the protocol) is the classic dataset signal.
    double_slash_in_path = '//' in f'{parsed.path}{parsed.query}'
    # If the https attempt fell back to plain http, score the real scheme.
    effective_scheme = urlsplit(fetched_url).scheme if fetched_url else parsed.scheme

    # --- page link/script/form statistics -------------------------------
    external_scripts = 0
    total_scripts = 0
    external_links = 0
    total_links = 0
    external_forms = 0
    total_forms = 0
    iframe_count = 0
    hidden_iframe_count = 0
    external_iframe_count = 0
    if soup:
        for tag in soup.find_all('script', src=True):
            total_scripts += 1
            src = tag.get('src', '')
            if src:
                src_reg_domain = registered_domain_of(urlsplit(src).hostname or '')
                if src_reg_domain and src_reg_domain != registered_domain:
                    external_scripts += 1
        for tag in soup.find_all('a', href=True):
            total_links += 1
            href = tag.get('href', '')
            if href.startswith('#') or href.startswith('javascript:'):
                pass
            elif href:
                href_reg_domain = registered_domain_of(urlsplit(href).hostname or '')
                if href_reg_domain and href_reg_domain != registered_domain:
                    external_links += 1
        for tag in soup.find_all('form'):
            total_forms += 1
            action = (tag.get('action') or '').strip().lower()
            if not action:
                external_forms += 1
            elif action.startswith('http'):
                action_reg_domain = registered_domain_of(urlsplit(action).hostname or '')
                if action_reg_domain and action_reg_domain != registered_domain:
                    external_forms += 1
        iframe_tags = soup.find_all('iframe')
        iframe_count = len(iframe_tags)
        hidden_iframe_count = sum(
            1
            for tag in iframe_tags
            if ('display:none' in str(tag.get('style', '')).lower() or tag.get('hidden') is not None)
            and not is_benign_embed(str(tag.get('src', '')), analysis_url)
        )
        external_iframe_count = sum(
            1
            for tag in iframe_tags
            if tag.get('src')
            and hostname_not_in_src(str(tag.get('src', '')), analysis_url)
            and not is_benign_embed(str(tag.get('src', '')), analysis_url)
        )

    # Avoid division by zero in the ratio features below.
    total_links = total_links or 1
    total_scripts = total_scripts or 1
    total_forms = total_forms or 1

    if not fetch_ok:
        # URL-only mode: everything page-dependent is 0 (unknown).
        feature_values = {
            'UsingIP': -1 if has_ip else 1,
            'LongURL': 1 if url_length < 54 else (0 if url_length < 75 else -1),
            'ShortURL': -1 if uses_shortener else 1,
            'Symbol@': -1 if '@' in normalized_url else 1,
            'Redirecting//': -1 if double_slash_in_path else 1,
            'PrefixSuffix-': -1 if '-' in registered_domain else 1,
            'SubDomains': 1 if subdomain_count <= 1 else (0 if subdomain_count == 2 else -1),
            'HTTPS': 1 if parsed.scheme == 'https' else -1,
            'DomainRegLen': 0,
            'Favicon': 0,
            'NonStdPort': -1 if parsed.port and parsed.port not in {80, 443} else 1,
            'HTTPSDomainURL': 0,
            'RequestURL': 0,
            'AnchorURL': 0,
            'LinksInScriptTags': 0,
            'ServerFormHandler': 0,
            'InfoEmail': 0,
            'AbnormalURL': 0,
            'WebsiteForwarding': 0,
            'StatusBarCust': 0,
            'DisableRightClick': 0,
            'UsingPopupWindow': 0,
            'IframeRedirection': 0,
            'AgeofDomain': 0,
            'DNSRecording': 0,
            'WebsiteTraffic': 0,
            'PageRank': 0,
            'GoogleIndex': 0,
            'LinksPointingToPage': 0,
            'StatsReport': 0,
        }
        signals = ['Page content could not be fetched, so only URL-based features were used.']
        signals.extend(deep_analysis['all_signals'])
        context = {
            'normalized_url': fetched_url or normalized_url,
            'domain': domain,
            'registered_domain': registered_domain,
            'signals': signals,
            'fetch_ok': fetch_ok,
            'fetch_status': fetch_status,
            'fetch_metrics': fetch_metrics,
            'analysis': deep_analysis,
        }
        if on_event:
            for name, value in feature_values.items():
                on_event('feature_extracted', name=name, value=value)
            on_event('rule_signals', signals=context['signals'])
        return feature_values, context

    feature_values = {
        'UsingIP': -1 if has_ip else 1,
        'LongURL': 1 if url_length < 54 else (0 if url_length < 75 else -1),
        'ShortURL': -1 if uses_shortener else 1,
        'Symbol@': -1 if '@' in normalized_url else 1,
        'Redirecting//': -1 if double_slash_in_path or redirect_hops > 3 else 1,
        'PrefixSuffix-': -1 if '-' in registered_domain else 1,
        'SubDomains': 1 if subdomain_count <= 1 else (0 if subdomain_count == 2 else -1),
        'HTTPS': 1 if effective_scheme == 'https' else -1,
        'DomainRegLen': 1 if len(registered_domain) >= 6 else -1,
        'Favicon': 1 if has_favicon else -1,
        'NonStdPort': -1 if parsed.port and parsed.port not in {80, 443} else 1,
        'HTTPSDomainURL': 1 if 'https' in registered_domain else -1,
        'RequestURL': 1 if external_scripts == 0 else (0 if external_scripts <= 2 else -1),
        'AnchorURL': 1 if external_links <= total_links * 0.3 else (0 if external_links <= total_links * 0.6 else -1),
        'LinksInScriptTags': 1 if external_scripts == 0 else (0 if external_scripts <= total_scripts * 0.5 else -1),
        'ServerFormHandler': 1 if external_forms == 0 else -1,
        'InfoEmail': -1 if has_email else 1,
        # Canonical/og tags almost always carry the domain on legit sites.
        'AbnormalURL': 1 if registered_domain and (registered_domain in html or registered_domain in page_source) else -1,
        # ≤1 hop is normal, 2-3 neutral, 4+ suspicious (dataset semantics).
        'WebsiteForwarding': 1 if redirect_hops <= 1 else (0 if redirect_hops <= 3 else -1),
        'StatusBarCust': -1 if 'window.status' in html else 1,
        'DisableRightClick': -1
        if 'oncontextmenu' in html or "addeventlistener('contextmenu'" in html or 'addeventlistener("contextmenu"' in html
        else 1,
        'UsingPopupWindow': -1 if 'window.open(' in html else 1,
        'IframeRedirection': -1 if hidden_iframe_count > 0 or iframe_count > 3 or external_iframe_count > 1 else 1,
        'AgeofDomain': 0,
        'DNSRecording': 1 if has_ip or domain else -1,
        'WebsiteTraffic': 0,
        'PageRank': 0,
        'GoogleIndex': 1 if fetch_ok else -1,
        'LinksPointingToPage': 1 if total_links > 0 else -1,
        'StatsReport': 1 if 'stats' in html or 'analytics' in html else -1,
    }

    if on_event:
        for name, value in feature_values.items():
            on_event('feature_extracted', name=name, value=value)

    signals = build_signals(feature_values)
    signals.extend(signal for signal in deep_analysis['all_signals'] if signal not in signals)
    context = {
        'normalized_url': fetched_url or normalized_url,
        'domain': domain,
        'registered_domain': registered_domain,
        'signals': signals,
        'fetch_ok': fetch_ok,
        'fetch_status': fetch_status,
        'fetch_metrics': fetch_metrics,
        'analysis': deep_analysis,
    }
    if on_event:
        on_event('rule_signals', signals=context['signals'])
    return feature_values, context


def build_signals(feature_values: dict[str, int]) -> list[str]:
    """Human-readable strings for the feature values that flagged."""
    signals: list[str] = []
    if feature_values['UsingIP'] < 0:
        signals.append('Hostname uses an IP address.')
    if feature_values['LongURL'] < 0:
        signals.append('URL length is unusually long.')
    if feature_values['ShortURL'] < 0:
        signals.append('Shortener domain detected.')
    if feature_values['Symbol@'] < 0:
        signals.append('URL contains an @ symbol.')
    if feature_values['Redirecting//'] < 0:
        signals.append('Suspicious redirect pattern found.')
    if feature_values['PrefixSuffix-'] < 0:
        signals.append('Domain contains a hyphen.')
    if feature_values['SubDomains'] < 0:
        signals.append('Many subdomains are present.')
    if feature_values['HTTPS'] < 0:
        signals.append('Connection is not HTTPS.')
    if feature_values['Favicon'] < 0:
        signals.append('Favicon is missing or inaccessible.')
    if feature_values['NonStdPort'] < 0:
        signals.append('Non-standard port detected.')
    if feature_values['InfoEmail'] < 0:
        signals.append('Email contact pattern found in page source.')
    if feature_values['WebsiteForwarding'] < 0:
        signals.append('Redirect chain detected.')
    if feature_values['IframeRedirection'] < 0:
        signals.append('Suspicious iframe pattern detected.')
    return signals
