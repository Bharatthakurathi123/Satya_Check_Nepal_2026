# Security — Threat Model & Measures

This document describes the threats SatyaCheck considers and the controls implemented
against them. It covers the fact-checking pipeline, the phishing scanner, user accounts,
and the admin/research dashboard.

## 1. Assets to protect

| Asset | Why it matters |
|---|---|
| User accounts & passwords | Credential theft enables impersonation |
| Auth tokens (JWT) | A leaked token grants API access as that user |
| Verification / phishing history & feedback | Personal usage data |
| Admin dashboard & aggregate data | Exposes all users' activity |
| AI provider API key & app secret | Cost abuse / token forgery if leaked |
| Integrity of verdicts | The product's whole value is trustworthy output |

## 2. Threat model

**Trust boundaries.** The browser is untrusted. Retrieved **web page content is untrusted**
(third-party). The backend and database are trusted. Secrets live only in `backend/.env`
(git-ignored) and are never sent to the client.

| # | Threat | Vector | Mitigation |
|---|---|---|---|
| T1 | **Prompt injection** | Malicious instructions embedded in a web page or claim reach the LLM | Evidence is labelled untrusted data, common injection phrases are neutralized, and a hardened system rule forbids obeying instructions found in data (see §3.4) |
| T2 | **Credential compromise** | Weak/stolen passwords, brute force | bcrypt-hashed passwords, min length, generic login errors, JWT expiry (§3.1–3.2) |
| T3 | **Broken access control** | A normal user calling admin endpoints | `require_admin` dependency on every `/api/admin/*` route; per-user history scoping (§3.3) |
| T4 | **Injection / malformed input** | Oversized, control-char, or malformed claims/URLs | Pydantic length caps + server-side sanitization of claims and URLs (§3.5) |
| T5 | **Token theft via XSS** | Script reads the token from storage | React escapes output by default; no `dangerouslySetInnerHTML`; CORS restricted to the dev origin (§3.6) |
| T6 | **Secret leakage** | Committing `.env`, exposing keys to the client | `*.env` git-ignored; secrets only server-side; key never returned in responses |
| T7 | **SSRF / fetch abuse** | The phishing scanner fetches arbitrary URLs | Bounded fetch timeout and page-size caps; URL normalized/validated before fetch (residual risk — see Limitations) |
| T8 | **Denial of service** | Flooding the verify/phishing endpoints | Input size caps; recommend a rate limiter / reverse proxy in production (residual — see Limitations) |

## 3. Security measures (implemented)

### 3.1 Password storage
Passwords are hashed with **bcrypt** (per-password salt) in `backend/security.py`; plaintext is
never stored or logged. Inputs are capped to bcrypt's 72-byte limit before hashing.

### 3.2 Authentication & sessions
Stateless **JWT** access tokens (HS256) signed with `SECRET_KEY`, carrying the user id, role,
and an expiry (`ACCESS_TOKEN_EXPIRE_MINUTES`). Login failures return a generic
"Invalid email or password" to avoid account enumeration.

### 3.3 Authorization
- `get_current_user` / `get_current_user_optional` resolve the bearer token to a user.
- `require_admin` gates all `/api/admin/*` endpoints — a non-admin token gets `403`.
- History (`/api/history`) is scoped to `user_id`, so users only see their own records.

### 3.4 Prompt-injection defense
- A **SECURITY RULE** in the system prompt declares the claim and evidence to be untrusted
  data and forbids following instructions found inside them.
- Evidence titles/content are run through `_neutralize_injection()` which strips control
  characters and redacts common attack phrases ("ignore previous instructions", "you are
  now…", role labels, "system prompt", etc.).
- The model is constrained to a **fixed JSON schema**, which is parsed/validated downstream,
  limiting the blast radius of a successful injection.

### 3.5 Input validation & sanitization
- Pydantic caps request size (`claim ≤ 5000`, `url ≤ 4096`) to reject oversized payloads early.
- `backend/validation.py` strips control characters and normalizes whitespace while preserving
  Unicode (Nepali/Devanagari), then the route enforces the 5–1000 char claim rule and a minimum
  URL length.

### 3.6 Transport, output & dependencies
- The frontend talks to the API through the Vite proxy (same origin in dev); CORS is restricted
  to the dev origin and should be tightened to the real origin in production.
- React escapes all rendered values; the PDF export builds HTML with an explicit `esc()` helper.
- Secrets are read from `backend/.env` (git-ignored); `.env.example` ships only placeholders.

## 4. Production hardening checklist
- Serve over **HTTPS**; set the real CORS origin.
- Add **rate limiting** (e.g. a reverse proxy or middleware) on `/api/verify*` and `/api/phishing-check*`.
- Use a strong, unique `SECRET_KEY` and rotate it if leaked (invalidates existing tokens).
- Restrict the phishing fetcher's network egress (block private/link-local ranges) to harden against SSRF.
- Run the database with least-privilege credentials and regular backups.

See also [LIMITATIONS.md](LIMITATIONS.md) for known gaps and planned work.
