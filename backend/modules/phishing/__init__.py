# Phishing-detection package.
#
# The pipeline is split by responsibility:
#   constants.py        — pure data: feature names, brand lists, keyword sets
#   domains.py          — hostname/registered-domain helpers (tldextract based)
#   net.py              — page fetching, favicon probe, TLS certificate checks
#   url_analysis.py     — lexical analysis of the URL itself
#   content_analysis.py — brand impersonation + page-content analysis
#   features.py         — the 30 ML feature values + human-readable signals
#   scoring.py          — rule-signal probability and the ML/rule blend
#
# modules/phishing_detector.py orchestrates these and owns the model.
