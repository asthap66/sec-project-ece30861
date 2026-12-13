# Mohit Phase 6 testing report — 2026-12-12

Branch: `mohit-phase6`, based on `2fea540` (the Phase 6 work plan commit). Not
pushed, merged, or deployed. This records the independent testing work and the
exact local validation. It does **not** invent any deployed, reciprocal,
coverage, revision, or reset-window result; those remain pending on Astha and
Srihari (see "Blockers").

## What this branch adds

1. **Regression coverage for the two documented Phase 5 service issues**
   (`tests/acceptance/test_phase5_known_issues.py`). Both were reproduced
   black-box against the integrated adapter and are captured as strict xfails
   owned by Astha/the pod, so they stay visible and flip to hard failures the
   moment they are fixed. See [the spec issues](#specification-issues).
2. **The test runner now reports the tested API revision.** The tester pytest
   plugin reads the target's `X-App-Commit` header from `GET /health` at the
   start of a run and records it as `target_version` in the run's JSONL, instead
   of leaving a "record it separately" placeholder
   (`tester/pytest_plugin.py`). It also tags a documented xfail in the JSONL so
   it is not confused with an ordinary skip.
3. **A results summarizer** (`scripts/summarize_results.py`) that reads the
   JUnit totals and the tester JSONL into counts, duration, tested revision, and
   an outcome breakdown (xfail separated from skip). CI now writes a
   `*-summary.json` next to each Phase 4 / Phase 5 JUnit + JSONL artifact.
4. **Tests for the new code**: `tests/tester/test_plugin_revision.py` (revision
   probe) and `tests/scripts/test_summarize_results.py` (summary parsing).

No production API behavior (Astha) or database/deployment behavior (Srihari)
was changed. The base-URL override already existed (`BASE_URL`/`API_KEY` in
`tests/acceptance/client.py`); only the revision reporting was added.

## Base URL override and revision reporting (Q4.1)

- The suite takes its target from `BASE_URL` (http or https; HTTPS required for
  non-local targets) and the key from `API_KEY` (`X-API-Key`). Neither is in
  source. The deployed tester accepts a `target_url` for approved pod URLs only.
- A run now records which revision it tested. `app.main` stamps every response
  with `X-App-Commit`; the plugin reads it from `/health` and writes it as
  `target_version`. If the target is unreachable or sends no header, the run
  records an explicit `unavailable: …` reason rather than a guess.

## Executed local validation (2026-12-12)

Run from the repository root on local Python 3.12.16. The database was a fresh
disposable PostgreSQL 16 container (Colima profile `mohit-phase6`, host port
`55440`); `API_KEY` was a throwaway local value; the app was served locally at
`http://127.0.0.1:8077`. `GIT_COMMIT` is unset at local build time, so the
locally served app reports `X-App-Commit: unknown` — that honest value appears
as the tested revision below.

| Command | Result |
| --- | --- |
| `uv run pytest --collect-only -q` | 514 collected (was 503 on `2fea540`; +11 new tests) |
| `uv run alembic upgrade head` (fresh disposable DB) | `0004 (head)` |
| `TEST_DATABASE_URL=<disposable> uv run pytest -m 'not acceptance' -q` | 384 passed, 130 deselected |
| `BASE_URL=<local> API_KEY=<local> ALLOW_DESTRUCTIVE_TESTS=1 uv run pytest -m acceptance -q` | 127 passed, 1 skipped (local-HTTPS), 2 xfailed (PH5-1, PH5-2) |
| Phase 4 via tester plugin (`-m phase4 … --junitxml …`) | 45 passed |
| Phase 5 acceptance via tester plugin (`-m 'phase5 and acceptance' …`) | 35 passed, 2 xfailed |
| `scripts.summarize_results` on the Phase 5 acceptance artifacts | total 37, passed 35, skipped 2, outcome breakdown `xfail=2` |
| `uv run ruff check .`; `uv run ruff format --check .`; `uv run mypy`; `git diff --check` | all passed (mypy 86 source files, format 142 files) |

The only non-xfail pytest skip in the full acceptance run is the pre-existing
HTTPS check skipped for a loopback HTTP target. The Starlette/httpx deprecation
warning is pre-existing.

## Failure classification

| Case | Outcome | Class | Owner |
| --- | --- | --- | --- |
| `test_ph5_1_filed_on_time_incident_is_not_overdue` | xfail | specification issue (service) | Astha / pod |
| `test_ph5_2_filing_before_determination_is_rejected` | xfail | specification issue (service) | Astha / pod |
| `test_deployment_uses_https` | skip (local target) | environment (local-only) | n/a |

No case is a test defect or an unexplained system defect on this branch. No
case was skipped to make CI pass.

## Specification issues

These are real, independently reproduced behaviors of the integrated code.
Both are **service/contract** issues (owner: Astha / the pod), not test or
persistence defects, and both need a pod decision before the regression tests
can assert a fixed result. Recorded in `docs/contract-issues.md` as PH5-1/PH5-2.

- **PH5-1 deadline-status after filing.** `GET /incidents/{id}/deadline-status`
  reports `OVERDUE` for an incident filed ON_TIME once the deadline passes,
  because `DecisionService.deadline_status` reads only the current decision's
  deadline and ignores the filing (`app/services/decisions.py`). Observed:
  filed ON_TIME, `as_of` 2025-12-01 → `{"status":"OVERDUE","businessDays":38}`,
  while incident detail is `FILED`. Expected (contract intent): no longer
  OVERDUE; NOT_APPLICABLE or a filed-specific state. The exact value is open,
  so the test only asserts that OVERDUE is wrong.
- **PH5-2 pre-determination filing accepted.** A filing dated before the
  decision's `determinedAt` is accepted as ON_TIME (filed 2025-09-10, decided
  2025-09-29 → 201 `ON_TIME`). Expected (likely): 400 naming `filedAt`, no
  filing recorded. A future `filedAt` beyond the calendar's 2025–2027 range is
  already a 400 (`DATE_OUT_OF_RANGE`) from the calendar, not from a filing-time
  check, so only the pre-determination case is an open defect.

When either is decided and fixed, remove the matching xfail (its strict mode
will already have turned the run red), assert the agreed result, and rerun the
deployed + reciprocal suites. Rerun requirement: the deployed Phase 5
acceptance selection and any cross-team run that exercises filing.

## Pending and blockers

No Phase 5 deployment, deployed test run, reciprocal cross-team run, coverage
value, final revision, or reset window exists on this branch. These are
unchanged from Phase 5 and remain owned by Srihari (deploy + operational
evidence) and the pod (reset window). They cannot be produced by the tester
alone. The deployed/reciprocal Q4.5/Q6.1 evidence currently on record is the
Phase 4 version `f551649`; it is not a Phase 5 deployed result and must not be
reported as one.
