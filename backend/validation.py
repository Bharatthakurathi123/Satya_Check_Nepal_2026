"""Input sanitization for user-supplied claims and URLs.

Strips control characters and normalizes whitespace while preserving Unicode
(so Nepali/Devanagari text is untouched). This is a first line of defense applied
before the pipeline runs; pydantic length limits and the route checks back it up.
"""

import re

# Control chars except tab (\x09), newline (\x0a), carriage return (\x0d).
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_INLINE_WS_RE = re.compile(r"[ \t\f\v]+")


def sanitize_text(text: str, max_length: int = 4000) -> str:
    if not isinstance(text, str):
        return ""
    text = _CONTROL_RE.sub("", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _INLINE_WS_RE.sub(" ", text)  # collapse runs of spaces/tabs, keep newlines
    return text.strip()[:max_length]


def sanitize_url(url: str, max_length: int = 2048) -> str:
    if not isinstance(url, str):
        return ""
    url = _CONTROL_RE.sub("", url)
    url = re.sub(r"\s+", "", url)  # URLs never contain whitespace
    return url.strip()[:max_length]
