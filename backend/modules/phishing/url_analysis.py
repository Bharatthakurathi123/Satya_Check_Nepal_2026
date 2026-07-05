# Lexical analysis of the URL itself — no network access here.

import math
import re
from typing import Any
from urllib.parse import urlsplit

from .constants import KNOWN_BRANDS, SUBDOMAIN_SOCIAL_ENGINEERING_KEYWORDS, SUSPICIOUS_TLDS, URL_KEYWORDS
from .domains import is_ip_address, registered_domain_of, tld_of


def shannon_entropy(value: str) -> float:
    if not value:
        return 0.0
    counts = {character: value.count(character) for character in set(value)}
    length = len(value)
    return -sum((count / length) * math.log2(count / length) for count in counts.values())


def looks_random_token(value: str) -> bool:
    """Deployment-hash style tokens ('2pblzyixx12b') — letters+digits+entropy."""
    token = re.sub(r'[^a-z0-9]', '', value.lower())
    if len(token) < 10:
        return False
    has_alpha = any(character.isalpha() for character in token)
    has_digit = any(character.isdigit() for character in token)
    if not has_alpha or not has_digit:
        return False
    return shannon_entropy(token) >= 3.0


def levenshtein(left: str, right: str) -> int:
    """Edit distance (insertions/deletions/substitutions) between two strings."""
    if left == right:
        return 0
    if not left:
        return len(right)
    if not right:
        return len(left)
    previous = list(range(len(right) + 1))
    for i, left_char in enumerate(left, start=1):
        current = [i]
        for j, right_char in enumerate(right, start=1):
            current.append(min(
                previous[j] + 1,          # deletion
                current[j - 1] + 1,       # insertion
                previous[j - 1] + (left_char != right_char),  # substitution
            ))
        previous = current
    return previous[-1]


def looks_like_brand(candidate: str, brand: str) -> bool:
    """Typosquat/homoglyph check covering substitutions AND inserted/dropped
    characters: 'paypa1' ≈ 'paypal', 'g00gle' ≈ 'google', and
    'connecctiips' ≈ 'connectips' (two inserted letters)."""
    substitutions = str.maketrans({'0': 'o', '1': 'l', '3': 'e', '4': 'a', '5': 's', '7': 't', '@': 'a'})
    normalized = candidate.translate(substitutions).replace('-', '')
    if normalized == brand:
        return True
    if min(len(normalized), len(brand)) < 5 or abs(len(normalized) - len(brand)) > 2:
        return False
    distance = levenshtein(normalized, brand)
    # Allow up to 2 edits for longer brand names (more room for typos without
    # colliding with unrelated words), 1 edit for shorter ones.
    return distance <= (2 if len(brand) >= 8 else 1)


def analyze_url(normalized_url: str, hostname: str, redirects: list[str]) -> dict[str, Any]:
    """Dissect the URL: keywords, entropy, lookalikes, structure red flags."""
    parsed = urlsplit(normalized_url)
    registered_domain = registered_domain_of(hostname)
    tld = tld_of(hostname)
    host_labels = [part for part in hostname.split('.') if part]
    registered_labels = [part for part in registered_domain.split('.') if part]
    subdomain_labels = host_labels[: max(len(host_labels) - len(registered_labels), 0)]
    subdomain_text = ' '.join(subdomain_labels).lower()
    path_and_query = f'{parsed.path} {parsed.query}'.lower()
    keyword_scope = f'{subdomain_text} {path_and_query}'
    encoded_chunks = re.findall(r'%[0-9a-fA-F]{2}', normalized_url)

    detected_keywords = sorted(keyword for keyword in URL_KEYWORDS if keyword in keyword_scope)
    subdomain_keywords = sorted(
        keyword
        for keyword in SUBDOMAIN_SOCIAL_ENGINEERING_KEYWORDS
        if re.search(rf'(^|[-_.]){re.escape(keyword)}($|[-_.])', subdomain_text)
    )
    random_subdomain_tokens = [
        token
        for label in subdomain_labels
        for token in re.split(r'[-_.]+', label)
        if looks_random_token(token)
    ]
    path_segments = [segment for segment in re.split(r'[/]+', parsed.path.lower()) if segment]
    random_path_segments = [
        segment for segment in path_segments if looks_random_token(segment.rsplit('.', 1)[0])
    ]
    subdomain_entropy = round(max((shannon_entropy(label) for label in subdomain_labels), default=0.0), 3)

    # Brand-lookalike detection against the registered domain label(s).
    # Compares the candidate domain to each brand's name AND to its official
    # domain labels, so 'connecctiips.com' is caught as a typo of connectips.com.
    lookalike_brands = []
    domain_label = registered_domain.split('.')[0]
    domain_tokens = [token for token in re.split(r'[-_.]+', domain_label) if token]
    for brand, legitimate_domains in KNOWN_BRANDS.items():
        if registered_domain in legitimate_domains:
            continue  # the real thing is never a lookalike of itself
        compact_brand = brand.replace(' ', '')
        official_labels = {registered_domain_of(domain).split('.')[0] for domain in legitimate_domains}
        targets = {compact_brand} | official_labels

        embeds_brand = any(
            target in registered_domain.replace('-', '') for target in targets if len(target) >= 5
        )
        resembles_brand = any(
            looks_like_brand(candidate, target)
            for target in targets
            for candidate in [domain_label, *domain_tokens]
        )
        if embeds_brand or resembles_brand:
            lookalike_brands.append(brand)

    signals = []
    if is_ip_address(hostname):
        signals.append('URL uses a numeric IP address instead of a domain.')
    if not hostname.isascii() or 'xn--' in hostname:
        signals.append('Domain contains Unicode or punycode characters that can support homograph attacks.')
    if tld in SUSPICIOUS_TLDS:
        signals.append(f'Suspicious or abuse-prone TLD detected: .{tld}.')
    if '-' in registered_domain:
        signals.append('Registered domain uses hyphens, which are common in brand-mimic domains.')
    if len(normalized_url) >= 100 or len(encoded_chunks) >= 4:
        signals.append('URL is unusually long or heavily encoded.')
    if parsed.port and parsed.port not in {80, 443}:
        signals.append(f'Non-standard URL port detected: {parsed.port}.')
    if len(host_labels) > 4:
        signals.append('Hostname uses excessive subdomain nesting.')
    if detected_keywords:
        signals.append(f'Sensitive URL keywords found: {", ".join(detected_keywords[:5])}.')
    if subdomain_keywords:
        signals.append(f'Social-engineering keywords found in subdomain: {", ".join(subdomain_keywords[:6])}.')
    if random_subdomain_tokens:
        signals.append('Random-looking deployment token found in subdomain.')
    if random_path_segments:
        signals.append('Random-looking path segment found in URL.')
    if subdomain_entropy >= 3.5 and any(character.isdigit() for character in subdomain_text):
        signals.append('Subdomain has high entropy with mixed digits and letters.')
    if len(redirects) > 2:
        signals.append('URL followed a multi-hop redirect chain.')
    if lookalike_brands:
        signals.append(
            'Domain name is a typosquat/lookalike of known brand(s): '
            f'{", ".join(sorted(set(lookalike_brands)))} — likely impersonation.'
        )

    return {
        'registered_domain': registered_domain,
        'tld': tld,
        'subdomain_count': max(len(host_labels) - 2, 0),
        'path_keywords': detected_keywords,
        'subdomain_keywords': subdomain_keywords,
        'random_subdomain_tokens': random_subdomain_tokens[:8],
        'random_path_segments': random_path_segments[:8],
        'subdomain_entropy': subdomain_entropy,
        'encoded_character_count': len(encoded_chunks),
        'lookalike_brands': sorted(set(lookalike_brands)),
        'redirect_count': max(len(redirects) - 1, 0),
        'signals': signals,
    }
