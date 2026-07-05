# Network layer: page fetching, favicon probing, TLS certificate inspection.

import socket
import ssl
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup

from .domains import hostname_not_in_src, is_benign_embed

REQUEST_HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/125.0.0.0 Safari/537.36'
    )
}

# fetch_page returns (final_url, soup, redirects, fetch_ok, status, metrics)
FetchResult = tuple[str | None, BeautifulSoup | None, list[str], bool, str, dict[str, Any]]


def fetch_page(normalized_url: str) -> FetchResult:
    """Fetch the page, trying https first and falling back to plain http.

    Many phishing pages are http-only; since bare input is normalized to
    https, retry over plain http before giving up on content analysis.
    """
    attempts = [normalized_url]
    if normalized_url.startswith('https://'):
        attempts.append('http://' + normalized_url[len('https://'):])

    for attempt_url in attempts:
        try:
            return _do_fetch(attempt_url)
        except Exception:
            continue

    # Both attempts failed — URL-only analysis with empty page metrics.
    return None, None, [], False, 'unavailable', {
        'http_status': None,
        'redirect_count': 0,
        'final_url': None,
        'content_length': None,
        'title': '',
        'iframe_count': 0,
        'hidden_iframe_count': 0,
        'external_iframe_count': 0,
        'favicon_found': False,
        'favicon_source': 'none',
        'script_count': 0,
        'form_count': 0,
        'anchor_count': 0,
        'ssl': inspect_ssl_certificate(normalized_url),
    }


def _do_fetch(url: str) -> FetchResult:
    response = requests.get(url, headers=REQUEST_HEADERS, timeout=6, allow_redirects=True)
    response.raise_for_status()
    final_url = response.url
    redirects = [item.url for item in response.history] + [final_url]
    soup = BeautifulSoup(response.text, 'html.parser')
    iframe_tags = soup.find_all('iframe')
    favicon_probe = probe_favicon(final_url or url)
    has_html_favicon = bool(
        soup.find('link', rel=lambda value: bool(value) and 'icon' in ' '.join(value).lower())
    )
    fetch_metrics = {
        'http_status': response.status_code,
        'redirect_count': max(len(response.history), 0),
        'final_url': final_url,
        'content_length': len(response.text or ''),
        'title': soup.title.get_text(strip=True) if soup.title else '',
        'iframe_count': len(iframe_tags),
        # Benign embeds (tag managers, video players…) are excluded so
        # ordinary sites are not flagged for a hidden GTM iframe.
        'hidden_iframe_count': sum(
            1
            for tag in iframe_tags
            if ('display:none' in str(tag.get('style', '')).lower() or tag.get('hidden') is not None)
            and not is_benign_embed(str(tag.get('src', '')), final_url or url)
        ),
        'external_iframe_count': sum(
            1
            for tag in iframe_tags
            if tag.get('src')
            and hostname_not_in_src(tag.get('src', ''), final_url or url)
            and not is_benign_embed(str(tag.get('src', '')), final_url or url)
        ),
        'favicon_found': has_html_favicon or favicon_probe,
        'favicon_source': 'html' if has_html_favicon else ('ico' if favicon_probe else 'none'),
        'script_count': len(soup.find_all('script', src=True)),
        'form_count': len(soup.find_all('form')),
        'anchor_count': len(soup.find_all('a', href=True)),
        'ssl': inspect_ssl_certificate(final_url or url),
    }
    return final_url, soup, redirects, True, 'fetched', fetch_metrics


def probe_favicon(page_url: str) -> bool:
    try:
        parsed_page = urlsplit(page_url)
        favicon_url = f'{parsed_page.scheme}://{parsed_page.netloc}/favicon.ico'
        response = requests.get(favicon_url, headers=REQUEST_HEADERS, timeout=4, allow_redirects=True)
        return response.status_code < 400 and len(response.content or b'') > 0
    except Exception:
        return False


def inspect_ssl_certificate(page_url: str) -> dict[str, Any]:
    """Pull the leaf certificate and judge it the way a browser would."""
    parsed = urlsplit(page_url)
    if parsed.scheme != 'https' or not parsed.hostname:
        return {'https': False, 'checked': False, 'reason': 'not_https'}

    hostname = parsed.hostname
    port = parsed.port or 443
    try:
        context = ssl.create_default_context()
        with socket.create_connection((hostname, port), timeout=3) as sock:
            with context.wrap_socket(sock, server_hostname=hostname) as secure_sock:
                cert = secure_sock.getpeercert()
    except ssl.SSLCertVerificationError as exc:
        # The certificate itself is bad (name mismatch, expired, untrusted
        # issuer, self-signed). This is a strong signal, not an unknown.
        return {
            'https': True,
            'checked': True,
            'verification_failed': True,
            'reason': (getattr(exc, 'verify_message', '') or str(exc))[:140],
        }
    except Exception as exc:
        # Network-level failure — we learned nothing about the certificate.
        return {'https': True, 'checked': False, 'reason': exc.__class__.__name__}

    subject = dict(item[0] for item in cert.get('subject', []) if item)
    issuer = dict(item[0] for item in cert.get('issuer', []) if item)
    common_name = subject.get('commonName', '')
    issuer_name = issuer.get('organizationName') or issuer.get('commonName') or ''

    issued_days_ago: int | None = None
    expires_days_from_now: int | None = None
    validity_days: int | None = None
    try:
        issued_ts = ssl.cert_time_to_seconds(cert['notBefore'])
        expires_ts = ssl.cert_time_to_seconds(cert['notAfter'])
        now_ts = datetime.now(timezone.utc).timestamp()
        issued_days_ago = int((now_ts - issued_ts) // 86400)
        expires_days_from_now = int((expires_ts - now_ts) // 86400)
        # Validity window distinguishes a fresh scam cert from a routine
        # 90-day Let's Encrypt renewal.
        validity_days = int((expires_ts - issued_ts) // 86400)
    except Exception:
        pass

    subject_names = [
        value.lower()
        for cert_type, value in cert.get('subjectAltName', [])
        if cert_type.lower() == 'dns'
    ]

    from .constants import FREE_CA_NAMES  # local import avoids a cycle

    return {
        'https': True,
        'checked': True,
        'verification_failed': False,
        'common_name': common_name,
        'issuer': issuer_name,
        'is_free_ca': issuer_name.lower().startswith(FREE_CA_NAMES)
        or any(name in issuer_name.lower() for name in FREE_CA_NAMES),
        'issued_days_ago': issued_days_ago,
        'expires_days_from_now': expires_days_from_now,
        'validity_days': validity_days,
        'hostname_matches': certificate_matches_host(hostname, common_name, subject_names),
    }


def certificate_matches_host(hostname: str, common_name: str, subject_names: list[str]) -> bool:
    candidates = subject_names or ([common_name.lower()] if common_name else [])
    for candidate in candidates:
        if candidate.startswith('*.') and hostname.endswith(candidate[1:]):
            return True
        if candidate == hostname:
            return True
    return False
