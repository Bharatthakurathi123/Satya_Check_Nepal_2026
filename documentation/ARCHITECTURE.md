# SatyaCheck Architecture

This document describes how the SatyaCheck backend works end-to-end: the two API
pipelines (claim verification and phishing detection), every module involved, and
how the pieces combine into a final score/verdict. For how the ML models were
trained, see [MODEL_TRAINING.md](MODEL_TRAINING.md).

## Overview

SatyaCheck is a FastAPI service with two independent features:

1. **Claim verification** (`POST /api/verify`) — given a short claim in English,
   Nepali, or Roman Nepali, the system detects the language, retrieves live web
   evidence, scores the writing style for bias, scores the credibility of the
   sources found, and asks the AI model to produce a verdict grounded in that evidence.
   A final numeric score is computed by blending the AI confidence, source
   credibility, and bias score.

2. **Phishing URL detection** (`POST /api/phishing-check`) — given a URL, the
   system fetches the page, extracts 30 structural/content features, runs them
   through a trained RandomForest classifier, and combines that with a
   rule-based "signal" score derived from deep heuristics (brand impersonation,
   SSL inspection, suspicious TLDs, credential-harvesting forms, etc.) to produce
   a verdict and risk score.

Both pipelines are implemented as plain Python modules under `backend/modules/`,
wired together in `backend/api/routes.py`.

## Project layout (runtime-relevant parts)

```
satya_scan/
├── backend/
│   ├── main.py            FastAPI app, mounts api.routes under /api
│   ├── config.py          paths, env vars (.env), tunables
│   ├── api/routes.py       /api/health, /api/verify, /api/phishing-check
│   ├── modules/
│   │   ├── input_processor.py    language detection + query generation
│   │   ├── web_retriever.py      multi-source web/news/Wikipedia search
│   │   ├── bias_analyzer.py      rule-based + ML writing-style bias score
│   │   ├── source_scorer.py      domain credibility scoring
│   │   ├── context_builder.py    builds the AI prompt
│   │   ├── rag_engine.py         calls the AI model, parses/repairs JSON, error handling
│   │   ├── aggregator.py         final score + bilingual verdict
│   │   └── phishing_detector.py  feature extraction + ML + signal scoring
│   ├── data/source_scores.csv    domain -> credibility score lookup
│   └── .env                       GEMINI_API_KEY, SECRET_KEY
├── frontend/                React/Vite UI, proxies /api -> 127.0.0.1:8000
└── training/models/          trained model artifacts (loaded at runtime)
```

`backend/config.py` defines the shared constants:

```python
BASE_DIR  = backend/
DATA_DIR  = backend/data
MODEL_DIR = <repo root>/training/models

GEMINI_API_KEY, SECRET_KEY   # from backend/.env
MAX_CLAIM_LENGTH = 1000, MIN_CLAIM_LENGTH = 5
DUCKDUCKGO_RESULTS = 4, TOP_EVIDENCE_COUNT = 5
FETCH_TIMEOUT = 5, MAX_PAGE_CHARS = 800
```

---

## Pipeline 1: Claim verification (`POST /api/verify`)

Request body: `{"claim": "<text, 5-1000 chars>"}`. The pipeline runs these
modules in order (see `backend/api/routes.py`):

```
InputProcessor.process(claim)
        |
        v
WebRetriever.retrieve_evidence(nepali_query, english_query, claim)
        |
        v
BiasAnalyzer.analyze(claim, detected_language)   (runs independently of evidence)
        |
        v
SourceScorer.score_evidence_list(evidence)
        |
        v
ContextBuilder.build_prompt(claim, language, evidence, bias_result, source_score)
        |
        v
RAGEngine.verify(prompt, language)   -> calls the AI model
        |
        v
Aggregator.compute_final(rag_result, bias_result, source_score, language)
```

### 1. InputProcessor — language detection & query generation

`backend/modules/input_processor.py`

- **`detect_language(text)`** classifies the claim into one of `NEPALI`,
  `ROMAN_NEPALI`, `MIXED`, or `ENGLISH`:
  - Devanagari character ratio > 0.5 → `NEPALI`
  - Devanagari ratio between 0.2 and 0.5 → `MIXED`
  - Mostly-ASCII text (>0.9 ASCII) that matches ≥2 words from a curated
    60-word `ROMAN_NEPALI_WORDS` list (e.g. "le", "ko", "maa", "vayo",
    "cha") → `ROMAN_NEPALI`
  - Falls back to `langdetect`; if it returns `ne` → `NEPALI`
  - Otherwise → `ENGLISH`
- **`extract_entities(text, language)`** pulls out capitalized
  words/phrases (proper nouns) as candidate entities for search.
- **`generate_search_queries(text, language)`** strips Nepali/Roman-Nepali
  grammatical particles (postpositions like ले/को/मा, "le"/"ko"/"maa", verb
  endings like "vayo"/"cha") to produce a clean `english_query` and
  `nepali_query` keyword set, e.g. `"Hantavirus le 10000 maanchhe
  maarisakyo"` → `"Hantavirus 10000"`.
- **`process(text)`** returns a `ProcessedInput` with
  `detected_language`, `original_text`, `english_query`, `nepali_query`.

### 2. WebRetriever — multi-source evidence gathering

`backend/modules/web_retriever.py`

`retrieve_evidence(nepali_query, english_query, original_claim)` runs many
searches **concurrently** via `asyncio` + a thread executor:

- For each query produced by `build_news_queries(...)` (Nepali and English
  variants), it runs a batch of:
  - `search_google_news_rss` (Google News RSS)
  - `search_bing_news_rss` (Bing News RSS)
  - `search_ddgs_news` (DuckDuckGo News via `ddgs`)
  - `search_ddgs` (DuckDuckGo general text search)
- Plus, in parallel: a Google "statistics facts" search
  (`search_google`/`googlesearch`), and `search_wikipedia_smart` for both
  the English and Nepali query.
- Results are merged, de-duplicated by normalized URL
  (`normalize_url` — strips query/fragment, unwraps Bing redirect URLs).
- If fewer than 2 results were found, an extra Wikipedia search on the
  first keyword is attempted.
- The top 30 merged results have their page content fetched
  (`fetch_page_content`, capped at `MAX_PAGE_CHARS` = 800 chars,
  `FETCH_TIMEOUT` = 5s).
- Each result is tagged `language: "NE"` or `"EN"` based on whether it
  contains Devanagari characters.
- A Wikipedia summary for the first keyword of the English query is
  appended as an extra evidence item if not already present.
- **`rank_evidence(claim, evidence_list)`** scores relevance via a
  TF-IDF `char_wb` (3,5)-gram cosine similarity between the claim and each
  evidence item's title+content, then adjusts:
  - `+0.05` if the source domain is in `NEWS_DOMAINS` (10 trusted Nepali
    news sites: ekantipur.com, kathmandupost.com, onlinekhabar.com,
    thehimalayantimes.com, myrepublica.nagariknetwork.com, etc.)
  - `+0.03` if the result has a publish date
  - `+0.0–0.3` boost based on how many named people from the claim appear
    in the evidence text (`extract_search_terms`); if none of the named
    people match, the base similarity score is multiplied by `0.55`
  - `-0.35` penalty if the domain is a social media domain
    (`SOCIAL_DOMAINS`: facebook.com, instagram.com, x.com, twitter.com,
    tiktok.com, youtube.com)
- Returns the **top 5** ranked evidence items.

### 3. BiasAnalyzer — writing-style bias score

`backend/modules/bias_analyzer.py`

Computes a `bias_score` (0 = neutral, 1 = highly biased) for the **claim
text itself** (independent of retrieved evidence):

- **Rule-based component** (`_rule_based`): lowercases the text and checks
  it against two lexicons per language family
  (English vs. Nepali/Roman-Nepali/Mixed):
  - "Emotional/loaded" words (e.g. "shocking", "bombshell", "conspiracy",
    "exposed", "propaganda" / भयावह, सनसनी, षड्यन्त्र, धोका) → `+0.15`
    each, flagged as `emotional:<word>`
  - "Vague sourcing" phrases (e.g. "sources say", "allegedly", "critics
    say" / "एक सूत्रले भन्यो", "सुनिएको छ") → `+0.20` each, flagged as
    `vague:<phrase>`
  - Capped at `1.0`.
- **ML component**: if `training/models/{english,nepali}_bias_model.pkl`
  load successfully (TF-IDF + LogisticRegression, see
  [MODEL_TRAINING.md](MODEL_TRAINING.md)), the appropriate model (selected
  by detected language) predicts `P(biased)` for the raw claim text.
- **Final blend**: `bias_score = 0.60 * ml_score + 0.40 * rule_score`,
  capped at `1.0`. `method` is reported as `"TF-IDF+LR"`.
- If the models fail to load or `predict_proba` errors, falls back to pure
  `rule_score` with `method="rule-based"` / `"rule-based-fallback"`.

### 4. SourceScorer — domain credibility

`backend/modules/source_scorer.py`

- Loads `backend/data/source_scores.csv` into a `domain -> score` map at
  startup.
- `score_url(url)` matches, in order: full path, exact host, then the
  registered domain (via `tldextract`) against `score_map`. If nothing
  matches, falls back to a **TLD-based default**:
  - `gov.np` 0.92, `gov` 0.90, `edu.np` 0.88, `edu` 0.87, `org.np` 0.72,
    `org` 0.68, `com` 0.58, `com.np` 0.55, `net` 0.55, `io` 0.50,
    default `0.45`
- `score_evidence_list(evidence)` returns the **average** score across the
  evidence URLs (used as the claim's overall `source_score`).

### 5. ContextBuilder — AI prompt construction

`backend/modules/context_builder.py`

Builds a system prompt + user prompt for the AI model:

- System prompt sets the assistant's role (bilingual fact-checker), the
  **language rule** (NEPALI → respond in Devanagari; ENGLISH/ROMAN_NEPALI/
  MIXED → respond in English), instructs the model to **trust retrieved
  evidence over its training data** for current events, defines the 6
  allowed verdicts (`VERIFIED`, `LIKELY TRUE`, `UNCERTAIN`,
  `LIKELY MISLEADING`, `FALSE`, `NOT VERIFIED`) and confidence calibration
  bands (0.85-0.95 strong evidence ... 0.10-0.39 weak evidence, never 0.0
  if any evidence/knowledge exists).
- User prompt includes the claim, detected language, the bias score/flags,
  the average source credibility, and up to 5 evidence items (title, URL,
  credibility, language, first 800 chars of content).
- If the combined prompt exceeds 25,000 characters, evidence content is
  truncated to 300 chars per item and the prompt is rebuilt.
- Requests a strict JSON response:
  `{"verdict", "confidence", "reasoning", "citations", "recommendation"}`.

### 6. RAGEngine — AI model call with fallback & error handling

`backend/modules/rag_engine.py`

- Configured with `GEMINI_API_KEY`. Primary model: **`gemini-2.5-flash`**,
  with fallbacks `gemini-2.0-flash` and `gemini-flash-latest` tried in
  order if the primary fails.
- `generation_config`: `temperature=0.1`, `top_p=0.8`,
  `max_output_tokens=1500`.
- `clean_json_response` strips ```` ```json ```` fences, extracts the
  `{...}` substring, and removes trailing commas before `json.loads`.
- If JSON parsing fails, `_extract_partial_result` uses regex to pull
  `verdict`/`confidence`/`reasoning` out of a truncated/malformed response
  as a best-effort fallback (defaults `confidence=0.5` if missing).
- `classify_exception` maps the AI SDK errors to error codes:
  `GEMINI_MODEL_NOT_FOUND`, `GEMINI_QUOTA_EXCEEDED`,
  `GEMINI_RATE_LIMITED`, `GEMINI_SERVICE_UNAVAILABLE`,
  `GEMINI_JSON_PARSE_ERROR`, `GEMINI_UNKNOWN_ERROR`.
- If **all** models fail, returns `status="model_unavailable"` with a
  bilingual "AI verification is temporarily unavailable" message and
  `error_code` set (quota errors take priority if any model hit one).
- On success, returns `status="ok"` with the parsed
  `verdict/confidence/reasoning/citations/recommendation`.

### 7. Aggregator — final score & bilingual verdict

`backend/modules/aggregator.py`

- If `rag_result.status != "ok"` (model unavailable): returns
  `verdict="SYSTEM_UNAVAILABLE"` (localized), `final_score=None`,
  `confidence=None`, `ai_available=False`, but still includes whatever
  evidence/breakdown was computed.
- Otherwise, computes:

  ```
  final_score = round(
      rag_confidence * 0.50
    + source_score   * 0.30
    + (1 - bias_score) * 0.20,
    3
  )
  ```

  Then applies floors based on the raw verdict:
  - `VERIFIED` or `LIKELY TRUE` → `final_score = max(final_score, 0.60)`
  - `FALSE` → `final_score = max(final_score, 0.65)`
- **`localize_verdict`** maps the 7 verdict states (including
  `SYSTEM_UNAVAILABLE`) to Nepali (Devanagari) when
  `detected_language == "NEPALI"`, otherwise leaves them in English.
- Returns `status`, `verdict` (localized), `final_score`, `confidence`
  (raw RAG confidence), `reasoning`, `citations`, `recommendation`, and a
  `breakdown` dict (`rag_confidence`, `source_score`, `bias_score`,
  `bias_flags`).

### Response shape (`/api/verify`)

`backend/api/routes.py` assembles the final JSON, adding `bias_method` to
`breakdown` and an `evidence_used` list (source, url, title, 200-char
snippet, language) plus `processing_ms`.

---

## Pipeline 2: Phishing detection (`POST /api/phishing-check`)

Request body: `{"url": "<any url or bare domain>"}`. Implemented entirely
in `backend/modules/phishing_detector.py` (`PhishingModelService`).

```
normalize_url(url)
        |
        v
is canonical trusted domain? --yes--> short-circuit "SAFE" (_trusted_prediction)
        |  no
        v
extract_features(url)
   ├── _fetch_page(url)           live HTTP GET, parse HTML, SSL inspection
   ├── _build_deep_analysis(...)  4 categories: url_domain, brand_impersonation,
   │                                page_content, ssl
   └── 30 FEATURE_COLUMNS (-1/0/1) for the trained ML model
        |
        v
ML model.predict_proba(features)  -> phishing_probability
        |
        v
_signal_probability(features, context) -> rule-based signal_probability
        |
        v
_resolve_final_probability(phishing_probability, signal_probability)
        |
        v
verdict thresholds -> SAFE / LOW_RISK / SUSPICIOUS / LIKELY_PHISHING / PHISHING
```

### 1. Trusted-domain allowlist short-circuit

`CANONICAL_TRUSTED_DOMAINS` is a hard-coded set of well-known domains: all
domains from `KNOWN_BRANDS` (paypal, google, amazon, apple, microsoft,
facebook, instagram, netflix, coinbase, binance, github, dropbox, chase,
bank of america, wells fargo — 14 brands) plus a list of major sites
(adobe.com, bbc.com, cnn.com, wikipedia.org, youtube.com, etc., 18 total
extras). If the request hostname (or its registered domain) is in this set,
`_trusted_prediction()` returns `verdict="SAFE"`, `final_probability=0.05`,
without running the model — avoiding false positives on sites the model
might otherwise flag (e.g. due to many subdomains or redirects).

### 2. Page fetch & deep analysis

`_fetch_page(url)`:
- HTTP GET with a desktop Chrome `User-Agent`, 6s timeout, follows
  redirects.
- Parses HTML with BeautifulSoup; counts iframes (incl. hidden/external),
  forms, scripts, links; probes `/favicon.ico`.
- `_inspect_ssl_certificate(url)`: opens a raw TLS socket, reads the peer
  certificate — common name, issuer, whether the issuer is a free CA
  (Let's Encrypt / ZeroSSL / Google Trust Services), certificate age
  (`issued_days_ago`/`expires_days_from_now`), and whether the cert's
  CN/SAN actually matches the requested hostname
  (`hostname_matches`, supports wildcard `*.` certs).
- If the fetch fails entirely, `fetch_status="unavailable"` and most
  content-derived features default to neutral/0.

`_build_deep_analysis(...)` produces 4 signal categories:

- **`url_domain`** (`_analyze_url`): registered domain, TLD, subdomain
  count/entropy, `SUSPICIOUS_TLDS` membership (`.xyz .tk .ml .ga .cf .gq
  .top .club .online .click .work .quest`), sensitive `URL_KEYWORDS`
  (login/verify/secure/banking/...), social-engineering subdomain keywords,
  random-looking subdomain/path tokens (Shannon-entropy based), redirect
  chain length, and **brand lookalikes** (Levenshtein-ish character
  substitution check, e.g. `paypa1` → `paypal`, against `KNOWN_BRANDS`).
- **`brand_impersonation`** (`_analyze_brand`): detects known brand names
  mentioned in the page title/text whose registered domain doesn't match
  that brand's legitimate domains (`mismatched_brands`), and detects assets
  (img/script/link) loaded from a legitimate brand domain while the page
  itself is hosted elsewhere (`brand_asset_links`).
- **`page_content`** (`_analyze_content`): counts password inputs, hidden
  inputs, cross-domain form submissions, `SENSITIVE_FIELD_PATTERNS` matches
  (password/credit card/OTP/2FA/seed phrase/private key/...), JS
  obfuscation (`eval(`, `atob(`, etc.), browser-inspection blockers
  (`contextmenu`, `return false`), `URGENCY_PATTERNS` phrases ("verify
  immediately", "account will be closed", "act now", ...), and
  seed-phrase/recovery-phrase prompts (common in crypto-wallet phishing).
- **`ssl`**: whether the host is on a free app-hosting domain
  (`_is_free_host`: vercel.app, netlify.app, github.io, pages.dev, web.app,
  firebaseapp.com, appspot.com, railway.app, fly.dev, herokuapp.com),
  TLS hostname mismatch, and recently-issued certificates (<30 days).

### 3. Feature extraction (30 features for the ML model)

`extract_features(url)` derives the **30 `FEATURE_COLUMNS`** the trained
model expects (each `-1`/`0`/`1`, matching the original Kaggle phishing
dataset's encoding), e.g.:

- `UsingIP` (-1 if hostname is a raw IP)
- `LongURL` (1 if <54 chars, 0 if <75, else -1)
- `ShortURL` (-1 if a known shortener domain)
- `Symbol@`, `Redirecting//`, `PrefixSuffix-`, `SubDomains`, `HTTPS`
- `DomainRegLen`, `Favicon`, `NonStdPort`, `HTTPSDomainURL`
- `RequestURL`/`AnchorURL`/`LinksInScriptTags` (ratio of
  cross-domain scripts/links)
- `ServerFormHandler`, `InfoEmail`, `AbnormalURL`, `WebsiteForwarding`
- `StatusBarCust`, `DisableRightClick`, `UsingPopupWindow`,
  `IframeRedirection` (from raw HTML heuristics)
- `AgeofDomain`, `WebsiteTraffic`, `PageRank`, `StatsReport`,
  `DNSRecording`, `GoogleIndex`, `LinksPointingToPage` (best-effort
  proxies; several default to neutral `0` when not computable, since the
  original dataset's WHOIS/Alexa-based features aren't available live)

If the page fetch fails, only URL-derived features are computed and the
rest default to `0`.

### 4. ML prediction

The 30 features are assembled into a single-row DataFrame and passed to
`model.predict_proba`. The loaded model is `training/models/phishing/
best_model.pkl` (a RandomForest — see [MODEL_TRAINING.md](MODEL_TRAINING.md)
for how it was selected), with `random_forest.pkl` as a fallback if
`best_model.pkl` is missing. `phishing_probability` is `P(class == -1)`
(the dataset's "phishing" label).

### 5. Rule-based signal score

`_signal_probability(feature_values, context)` starts at `0.05` and adds
weighted increments for each risky signal found across the 4 categories
above — examples:

- Free hosting (`+0.32`), raw IP (`+0.20`), shortener (`+0.15`), suspicious
  TLD (`+0.12`), brand lookalike domain (`+0.24`)
- Hidden/external iframes (`+0.18`), brand-mismatched content (`+0.20` /
  `+0.28` for known-brand mismatch), cross-domain credential forms
  (`+0.25`), seed-phrase requests (`+0.45`, the single largest weight),
  password fields (`+0.16`), urgency language (`+0.10`)
- TLS hostname mismatch (`+0.20`), certificate issued <30 days ago
  (`+0.08`)

The total is capped at `0.99`.

### 6. Final probability blend

`_resolve_final_probability(phishing_probability, signal_probability)`:

```python
if signal_probability > 0.5 and phishing_probability < 0.3:
    # rule-based signals strongly disagree with a "safe" model verdict —
    # trust the signals, but let the model pull it down slightly
    final = max(signal_probability, signal_probability*0.85 + phishing_probability*0.15)
elif phishing_probability > 0.7 and signal_probability < 0.4:
    # model is confident "phishing" but few explicit signals fired —
    # weight the model heavily but don't fully ignore the lack of signals
    final = max(phishing_probability*0.7 + signal_probability*0.3, phishing_probability*0.85)
else:
    # otherwise take whichever is more alarming, or their average
    final = max(phishing_probability, signal_probability,
                 phishing_probability*0.5 + signal_probability*0.5)
```

(rounded, capped at `0.99`)

### 7. Verdict thresholds

| `final_probability` | Verdict | Recommendation |
|---|---|---|
| ≥ 0.80 | `PHISHING` | Do not trust this site. Verify the domain directly and avoid entering credentials. |
| ≥ 0.60 | `LIKELY_PHISHING` | Treat this site as dangerous unless you can independently verify ownership and intent. |
| ≥ 0.45 | `SUSPICIOUS` | Proceed carefully. Review the domain, certificate, and sender details before trusting it. |
| ≥ 0.25 | `LOW_RISK` | Some weak risk indicators are present. Verify the URL context before entering sensitive data. |
| < 0.25 | `SAFE` | The model did not find strong phishing indicators, but continue normal browser checks. |

`risk_score = final_probability * 100`, `confidence = round(final_probability, 2)`.

### Response shape (`/api/phishing-check`)

Includes `verdict`, `risk_score`, `confidence`, `class_probabilities`,
`signal_probability`, `final_probability`, human-readable `reasoning`
(top signals + model/signal/final scores), `recommendation`, the raw
`signals` list, `feature_values` (all 30), `fetch_metrics`, the full
`analysis` (4 categories), and a `breakdown` summary.

---

## API reference

| Endpoint | Method | Body | Notes |
|---|---|---|---|
| `/api/health` | GET | — | `{"status": "ok", "message": "SatyaCheck is running"}` |
| `/api/verify` | POST | `{"claim": str}` (5-1000 chars) | Runs the claim-verification pipeline above |
| `/api/phishing-check` | POST | `{"url": str}` | Runs the phishing-detection pipeline above |

`GET /` (root, outside `/api`) returns a small JSON pointer to `/docs`,
`/api/health`, `/api/verify`.

## Configuration

`backend/.env` (gitignored — copy `backend/.env.example` to `backend/.env` and
fill in real values):

- `GEMINI_API_KEY` — required for `/api/verify` to produce AI verdicts.
  Without it, `RAGEngine.ready = False` and every `/api/verify` call
  returns `status="model_unavailable"`.
- `SECRET_KEY` — application secret (currently unused by routes, reserved
  for future auth).

## Running the system

### 1. Set up the environment (first time only)

```bash
python3 -m venv venv-linux
./venv-linux/bin/pip install -r requirements.txt
cp backend/.env.example backend/.env
# then edit backend/.env and set GEMINI_API_KEY / SECRET_KEY
```

### 2. Backend

The easiest way is the helper script at the project root:

```bash
./start-backend.sh
```

which is equivalent to:

```bash
cd backend
../venv-linux/bin/python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

The API is then available at `http://127.0.0.1:8000` (interactive docs at `/docs`).

### 3. Frontend

```bash
./start-frontend.sh
```

which is equivalent to:

```bash
cd frontend
npm install   # first time only
npm run dev   # Vite dev server, proxies /api -> 127.0.0.1:8000
```
