# Cybersecurity Incident Disclosure API (ECE 30861)

An authenticated JSON HTTP API that helps a public company track cybersecurity
incidents toward the SEC's disclosure rule, **Form 8-K Item 1.05**: a material
incident must be disclosed within four business days of the company deciding it
is material. Users record incidents and evidence, record human materiality
decisions linked to that evidence, correct decisions without losing history,
see the computed filing deadline and its status, record the 8-K filing
(classified ON_TIME or LATE), and retrieve an ordered audit timeline.

The system computes and records; **materiality itself stays a human judgment.**

Team: Srihari Srikanth, Astha Patel, Mohit Manna.

## Status (Phase 6, final delivery)

| | |
| --- | --- |
| Deployed API | https://incident-api-356019173418.us-central1.run.app (Cloud Run `incident-api`, revision `incident-api-00013-nj8`) |
| Deployed tester | https://incident-tester-356019173418.us-central1.run.app (Cloud Run `incident-tester`, revision `incident-tester-00011-pzd`) |
| Release | `9f83518` (deployed 2026-12-14 01:34 UTC; `integration` / `main`); every response carries `X-App-Commit` |
| Database | Cloud SQL PostgreSQL 16 (`incident-db`), Alembic head `0004` |
| Shared specification | [docs/intra-pod-spec.md](docs/intra-pod-spec.md), clarifications in [docs/contract-issues.md](docs/contract-issues.md) |

Everything except `GET /health` needs the `X-API-Key` header. The key is shared
with graders and podmates through the course's private channel only; it is
never in this repository.

## What it does

| Operation | Purpose | Requirements |
| --- | --- | --- |
| `GET /health` | Public liveness check | REQ-15 |
| `POST /incidents`, `GET /incidents/{id}` | Create and retrieve an incident (with its evidence, decision history and filing) | REQ-01, REQ-02, REQ-07 |
| `POST /incidents/{id}/evidence` | Attach evidence to one incident | REQ-03 |
| `POST /incidents/{id}/decisions` | Record a human MATERIAL / NOT_MATERIAL decision citing that incident's evidence | REQ-04, REQ-05, REQ-08 |
| `GET /incidents/{id}/deadline-status` | Deadline and status (NOT_APPLICABLE, PENDING, OVERDUE), optional `as_of` | REQ-09, REQ-10 |
| `POST /incidents/{id}/corrections` | Correct the current decision; the original stays in history | REQ-06, REQ-07 |
| `POST /incidents/{id}/filing` | Record the 8-K filing; classified ON_TIME or LATE with business days late | REQ-11 |
| `GET /incidents/{id}/timeline` | Ordered audit timeline, evidence counts, days from discovery to determination | REQ-12 |
| `POST /reset` | Clear all test data (course testing) | REQ-14 |
| `POST /test/setup`, `GET /test/report` | Course cross-team testing interface (per-session code coverage) | course spec |

Key rules, enforced in code and in the database:

- **Deadline:** the fourth business day after the Eastern-time date of the
  determination; business days skip weekends and US federal holidays
  2025–2027. Dates outside that range are refused (`DATE_OUT_OF_RANGE`)
  rather than guessed.
- **Append-only:** nothing is edited or deleted; a correction is a new decision
  row linked to the one it replaces.
- **Integrity in the database:** composite foreign keys keep evidence within
  its incident, a unique key allows one filing per incident, and writes to an
  incident are serialized with a row lock.

Models: [docs/models/](docs/models/README.md), including the design
requirements the tester reports as model coverage
([design-requirements.md](docs/models/design-requirements.md)).

## Run it locally

Needs Python 3.12, [uv](https://docs.astral.sh/uv/) and Docker. Full guide:
[docs/setup.md](docs/setup.md).

```sh
cp .env.example .env              # local placeholders only; .env is git-ignored
uv sync
docker compose up -d db           # PostgreSQL 16
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

## Test it

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy
uv run pytest -m "not acceptance"                       # unit + database (set TEST_DATABASE_URL)
BASE_URL=http://127.0.0.1:8000 API_KEY=<key> ALLOW_DESTRUCTIVE_TESTS=1 \
  uv run pytest -m acceptance -p tester.pytest_plugin   # black-box HTTP acceptance suite
```

CI (`.github/workflows/ci.yml`) runs all of these against a disposable
PostgreSQL, plus AC-16 persistence across an app restart and the response-time
check, and blocks merges on failure.

**Cross-team tester** (`tester/`, deployed as `incident-tester`): `POST
/test/setup` with a `target_url`, then `POST /test/run`; the report has
per-test outcomes and code, component, system and (for our own system) model
coverage. How to run it and target another service: [docs/cross-team-testing.md](docs/cross-team-testing.md).

## Latest results (2026-12-14, release `9f83518`, deployed)

| Run | Result |
| --- | --- |
| Our tester → our API | 131/131 pass; coverage code 1008/1164, component 10/10, system 16/16, model 16/18 |
| Team 13 (IncidentClock) tester → our API | 168 pass, 0 fail, 1 skip (their AC-02 list check; the contract has no list operation) |
| CI on `9f83518` | green (incl. pip-audit, gitleaks secret scan, Schemathesis API fuzzing) |
| Fuzzing (Schemathesis, 2026-12-13) | 3,603 generated requests after the NUL-byte fix: 0 server errors |
| Load test (2026-12-10, production) | 11,679 requests, 0 errors; p95 within 1 s up to ~17 concurrent clients |

All runs, with raw JUnit/JSONL and reports: [docs/test-results/](docs/test-results/README.md).

## Deploy and operate

```sh
PROJECT_ID=ece30861-project-62ca4b scripts/deploy_gcp.sh          # API from origin/integration
PROJECT_ID=ece30861-project-62ca4b ALLOWED_TARGETS=<pod system URLs> \
  scripts/deploy_tester_gcp.sh                                      # tester
```

Images are built by Cloud Build from a clean `git archive` and tagged with the
commit; the API applies migrations on start. Restart, logs, key rotation and
cost: [docs/deployment.md](docs/deployment.md). Monitoring (uptime check,
5xx and p95 alerts, dashboard) and the load test:
[docs/test-results/load-test-2026-12-10.md](docs/test-results/load-test-2026-12-10.md).

## Known limitations

- **PH5-2 wording:** filings dated before the current determination are
  rejected (`INVALID_FILED_AT`); the v1.1 ordering rule after corrections is
  still to be written down by the pods (Team 13's current suite passes).
- **No incident list endpoint** (ISSUE-01): the shared contract has none.
- **Single instance, default connection pool:** p95 exceeds 1 s above ~20
  concurrent clients; one instance is required by the in-memory testing
  interface.
- `POST /reset` is available in production because the course testing process
  needs it (key-protected and audited; Cloud SQL daily backups, 7 kept). No
  rate limiting. Security model and evidence: [docs/security.md](docs/security.md).

Details and owners: [docs/contract-issues.md](docs/contract-issues.md).

## Repository map

| Path | Contents |
| --- | --- |
| `app/` | FastAPI app: routes, services, storage, deadline calendar, holidays, auth, errors |
| `migrations/` | Alembic migrations `0001`–`0004` |
| `tester/` | Cross-team tester service and report builder |
| `tests/` | Unit, database, and acceptance suites (`tests/acceptance/` is what the tester runs) |
| `scripts/` | Deploy, persistence and performance checks, result summaries |
| `loadtest/` | k6 load test |
| `docs/` | Specification, models, contract issues, deployment, results, phase handoffs |

Phase plans and handoffs: [readme-phase4.md](readme-phase4.md),
[README-PHASE5.md](README-PHASE5.md), [README-PHASE6.md](README-PHASE6.md).
