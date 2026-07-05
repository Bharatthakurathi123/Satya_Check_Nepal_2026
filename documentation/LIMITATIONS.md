# Limitations & Future Scope

SatyaCheck is a research/educational prototype. This page is an honest account of what it
does **not** do well yet, and where it could go next.

## Limitations

### Model & verdict quality
- **LLM dependence.** Verdicts come from a hosted large-language-model API; output quality,
  availability, and rate limits are outside our control. When the model is unavailable, the
  verdict falls back to source/bias scoring only.
- **Evidence is only as good as web search.** Retrieval uses general web/DuckDuckGo + Wikipedia;
  obscure, very recent, or non-indexed Nepali claims may return weak or no evidence.
- **Prompt injection is mitigated, not eliminated.** A determined adversary controlling a page
  in the evidence set may still influence the model. We reduce, but cannot guarantee, immunity.
- **Bias detection is heuristic.** It relies on keyword lists plus a TF-IDF model and can both
  miss subtle bias and over-flag strong but legitimate wording.

### Phishing scanner
- **Feature-based, point-in-time.** The classifier scores URL/HTML features at scan time; it can
  miss cloaked pages, brand-new domains, or sites that behave differently for bots.
- **Fetch limits.** A short timeout and page-size cap mean some pages are scored on URL signals
  only. The fetcher is also a potential SSRF surface and should be network-restricted in production.
- **Dataset bias.** The model reflects its training dataset (~30 engineered features) and may
  generalize poorly to attack patterns absent from that data.

### Data, language & coverage
- **Bilingual, not omnilingual.** Optimized for Nepali and English; Roman Nepali and mixed text
  are handled but answered in English.
- **Source credibility list is small and manual.** Credibility scoring uses a curated table of
  ~40 domains; unknown domains get a neutral default.

### Platform & operations
- **No rate limiting / abuse controls** are built in — these belong at a reverse proxy in production.
- **Single-region, single-instance assumptions.** No horizontal-scaling, caching, or queueing layer.
- **Auth is access-token only** (no refresh tokens, email verification, password reset, or 2FA yet).
- **No automated migrations.** Tables are created on startup; schema changes need manual handling
  (e.g. add Alembic) once data must be preserved.

## Future scope
- **Stronger auth:** email verification, password reset, refresh tokens, optional 2FA, OAuth login.
- **Abuse protection:** rate limiting, CAPTCHA on auth, and per-user quotas.
- **Better evidence:** dedicated news/fact-check APIs, caching, and a larger curated source table
  with community contributions.
- **Model improvements:** fine-tuned/Nepali-specific models, calibration of confidence, and
  retrieval-augmented re-ranking of evidence.
- **Phishing depth:** screenshot/visual similarity for brand impersonation, WHOIS/age signals,
  and continuous model retraining with reported URLs.
- **Feedback loop:** use "report wrong result" submissions (already collected) to build an
  evaluation set and track accuracy over time in the admin dashboard.
- **Ops:** Dockerized deployment, Alembic migrations, structured logging/metrics, and CI.
- **Accessibility & i18n:** full UI localization and WCAG review.

See [SECURITY.md](SECURITY.md) for the threat model and implemented controls.
