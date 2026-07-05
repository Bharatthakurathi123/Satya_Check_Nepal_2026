# Hostname / registered-domain helpers shared by every analysis stage.

import ipaddress
from urllib.parse import urljoin, urlsplit, urlunsplit

import tldextract

from .constants import BENIGN_EMBED_DOMAINS, FREE_HOST_SUFFIXES

# Offline extractor (bundled suffix snapshot — no network, no cache writes).
TLD_EXTRACTOR = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)


def normalize_url(value: str) -> tuple[str, str | None, str]:
    """Normalize raw user input to (url, domain, hostname).

    Bare input like 'example.com' is assumed to be https; the fetch layer
    falls back to plain http if the https attempt fails.
    """
    raw = value.strip()
    if not raw:
        return '', None, ''

    parsed = urlsplit(raw if '://' in raw else f'https://{raw}')
    hostname = parsed.hostname or ''
    normalized = urlunsplit(
        (
            parsed.scheme or 'https',
            parsed.netloc,
            parsed.path or '',
            parsed.query or '',
            parsed.fragment or '',
        )
    )
    domain = hostname.lower() or None
    return normalized, domain, hostname.lower()


def is_ip_address(hostname: str) -> bool:
    try:
        ipaddress.ip_address(hostname)
        return True
    except ValueError:
        return False


def registered_domain_of(hostname: str) -> str:
    """eTLD+1 ('a.b.example.co.uk' → 'example.co.uk')."""
    extracted = TLD_EXTRACTOR(hostname)
    if extracted.domain and extracted.suffix:
        return f'{extracted.domain}.{extracted.suffix}'
    # No recognised public suffix (intranet names, test fixtures): best effort.
    parts = [part for part in hostname.split('.') if part]
    return '.'.join(parts[-2:]) if len(parts) >= 2 else hostname


def tld_of(hostname: str) -> str:
    extracted = TLD_EXTRACTOR(hostname)
    return extracted.suffix.split('.')[-1].lower() if extracted.suffix else ''


def is_free_host(hostname: str) -> bool:
    hostname = hostname.lower()
    return any(hostname.endswith(suffix) for suffix in FREE_HOST_SUFFIXES)


def hostname_not_in_src(src: str, page_url: str) -> bool:
    """True when src resolves to a different registered domain than the page.

    Relative srcs resolve against the page (same domain → False), and the
    comparison is on registered domains so 'evil-example.com.attacker.io'
    is not mistaken for 'example.com'.
    """
    try:
        src_host = (urlsplit(urljoin(page_url, src)).hostname or '').lower()
        page_host = (urlsplit(page_url).hostname or '').lower()
        if not src_host or not page_host:
            return False
        return registered_domain_of(src_host) != registered_domain_of(page_host)
    except Exception:
        return False


def is_benign_embed(src: str, page_url: str) -> bool:
    """Embeds from well-known analytics/social hosts are not phishing iframes."""
    try:
        src_host = (urlsplit(urljoin(page_url, src)).hostname or '').lower()
        return registered_domain_of(src_host) in BENIGN_EMBED_DOMAINS
    except Exception:
        return False
