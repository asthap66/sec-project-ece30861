# Security: threat model, controls and evidence

Owner: Srihari. Final release scope (Phase 6). Q9 of the Phase 6 report
summarizes this page.

## Assets, entry points, trust boundaries

| Asset | Why it matters |
| --- | --- |
| Incident, evidence, decision and filing records | Confidential incident details; integrity is the compliance record |
| Audit history (append-only decisions, filings, timeline) | Proof of who decided what, when; must not be rewritten |
| API key(s) | Full read/write access, including `POST /reset` |
| Database credentials (`database-url` secret) | Direct access to all records |
| Availability of the API | Deadline tracking is time-sensitive |

Entry points: the HTTPS API (all project routes, `/reset`, `/test/setup`,
`/test/report`), the public tester service, the deploy pipeline (GitHub →
Cloud Build → Artifact Registry → Cloud Run), and dependencies.

Trust boundaries (data-flow diagram: `docs/models/security-dfd.png`):
internet → Cloud Run API (TLS, API key); Cloud Run → Cloud SQL (Cloud SQL
connector, IAM, private credentials); Cloud Run → Secret Manager; tester →
target systems (allow-list); GitHub → Google Cloud (deploy credentials).

Attackers considered: an unauthenticated internet client; a holder of a valid
key (a podmate, grader, or a leaked key); a malicious or vulnerable
dependency. Out of scope: Google Cloud insiders and infrastructure compromise.

## Controls

| Control | Addresses (STRIDE) | Where |
| --- | --- | --- |
| API key on every route except `/health` and docs; constant-time compare; checked before routing, so unauthenticated requests learn nothing (401 first) | Spoofing, information disclosure | `app/auth.py` |
| Per-client keys (`API_KEYS`, optional): each client has its own revocable key, requests logged with the client ID (never the key); the shared key keeps the pod contract | Repudiation, spoofing (revocation) | `app/auth.py`, `app/main.py` |
| Audit log line for operations that delete data (`/reset`, `/test/setup`): client, status, request ID | Repudiation, tampering | `app/main.py` (`app.audit`) |
| HTTPS only (Cloud Run) | Information disclosure, tampering in transit | deployment |
| Secrets in Secret Manager; none in the repo or images | Information disclosure | `scripts/deploy_gcp.sh`, `.gitleaks.toml` |
| Append-only records; composite foreign keys, unique and CHECK constraints; row-locked writes | Tampering | `app/models.py`, `migrations/` |
| Errors as `{error, message}` without internals; NUL bytes and other bad input rejected as 400/404, never 500 | Information disclosure, DoS | `app/errors.py`, `app/schemas.py` |
| 1 MiB request-body cap (413, after auth) | Denial of service | `app/auth.py` |
| Security headers: `nosniff`, `no-store`, `X-Frame-Options: DENY`, `no-referrer` | Information disclosure (caching, sniffing, framing) | `app/main.py` |
| Logs never contain keys or bodies | Information disclosure | `app/main.py` |
| Tester only targets allow-listed pod URLs | Elevation (SSRF), DoS of third parties | `tester/main.py` |
| Cloud SQL automated daily backups (7 kept) + on-demand restore point | Tampering / DoS recovery (data loss) | Cloud SQL config (2026-12-13) |
| Locked dependencies; `pip-audit` and `gitleaks` block merges | Supply chain, secret leakage | `.github/workflows/ci.yml` |
| Fuzzing: Schemathesis (OpenAPI) in CI; Hypothesis property tests | DoS, input handling | CI, `tests/infrastructure/test_fuzz_findings.py`, `tests/unit/test_calendar_properties.py` |

## Evidence

- Authentication: AC-14 acceptance tests (missing/wrong key → 401 on every
  route), `tests/infrastructure/test_access_controls.py` (per-client keys,
  blank/malformed config never opens access, size cap after auth, headers,
  audit line).
- Fuzzing: Schemathesis against the API on 2026-12-13 found 43 server errors
  in 536 generated requests (NUL bytes in IDs and text fields → 500,
  CWE-158). Fixed; three reruns (seeds 1–3) made 3,603 requests with 0 server
  errors and all schema, status-code, header and auth checks passing
  (`docs/test-results/2026-12-13-fuzzing/`). Regression and Hypothesis tests
  fail without the fix (10 of 11).
- Dependencies: `pip-audit` found CVE-2026-126360 (opentelemetry-api) and
  PYSEC-2026-4320 (certifi); both upgraded, now clean.
- Secrets: `gitleaks` over the full history (76 commits): no secrets; 4 false
  positives (`ALLOW_DESTRUCTIVE_TESTS=1`) allow-listed.
- Backups: Cloud SQL backups enabled 2026-12-13; on-demand backup
  `1797210641047` SUCCESSFUL.

## Residual risks

| Risk | Consequence | Treatment |
| --- | --- | --- |
| One shared key is still required by the pod contract | A leaked shared key gives full access incl. `/reset` | Rotate via Secret Manager; issue per-client keys; propose roles in contract v1.1 |
| `/reset` and `/test/setup` exist in production (course testing) | A key holder can erase all data | Audit log + backups; remove from production outside the course |
| Public tester can be triggered by anyone | Unwanted resets of allow-listed pod systems | Allow-list; restrict access after grading |
| No rate limiting | Brute force on the key, load-based DoS (p95 > 1 s above ~20 clients) | Cloud Armor / API Gateway rate limits |
| No point-in-time recovery; restore never rehearsed | Up to a day of data loss; recovery time unknown | Enable PITR; test a restore |
| Single instance, zonal database | Availability | See Q7 |
