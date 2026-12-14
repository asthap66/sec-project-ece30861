# Test results

Owner: Mohit. Feeds submission Q4 and Q6.

Record real runs only. For each run, include: commit/tag, date, target (local, our deployment, or the other team's deployment), totals, failures, skips, and issue owners.

For Phase 5, [the requirement matrix](../phase5/requirement-test-matrix.md)
separates validated independent fixture inputs from unimplemented route
acceptance. Save actual local/deployed JUnit and JSONL files only after those
runs; use the [cross-team runbook](../phase5/cross-team-runbook.md) for both
testing directions.

## Runs

| Date | Target | Result |
| --- | --- | --- |
| 2026-10-16 | Local Docker Compose (`f6b8df6`) | [AC-16 and acceptance, all passing](2026-10-16-local-ac16.md) |
| 2026-10-18 | Our deployment, earlier versions (`ed5f449` / `f2b607c`) | [48 passed acceptance; 100/100 persisted; 200/200 under 1 s](2026-10-18-deployed.md) |
| 2026-10-18 | Our deployment, final version `f551649` | [Tester run by Srihari: 48 pass. Keyless subset by Mohit: 7 passed, 41 skipped. AC-16 below](2026-10-18-deployed-f551649.md) |
| 2026-10-19 | Our deployment, final version `f551649` | [AC-16 pass: 100/100 persisted, 200/200 under 1 s (p95 65 ms), reset cleared all 100. First attempt invalid (other team's tester reset us mid-run)](2026-10-19-ac16-deployed.md) |
| 2026-10-18 | Other team's deployment (incident-clock) | [Our suite: 45 passed, 0 failed, 3 skipped (reset tests, on purpose)](2026-10-18-cross-team-ours-on-theirs.md) |
| 2026-12-10 | Local, release `60ae07d` | [502 passed, 0 failed, 1 skipped (HTTPS, local)](2026-12-10-final-release-60ae07d/) |
| 2026-12-10 | Our deployment, production load test | [11,679 requests, 0 errors; p95 within 1 s up to ~17 concurrent clients](load-test-2026-12-10.md) |
| 2026-12-13 | Local, PR #20 head `349b9ec` | [424 unit/DB; acceptance Phase 3 47 + 1 skip, Phase 4 45, Phase 5 fixtures 46, Phase 5 37; AC-16 100/100](2026-12-13-pr20-349b9ec/) |
| 2026-12-13 | Team 13 tester → our deployment `f3f6171` | [160 pass, 5 fail, 1 skip (before PR #21/#22)](2026-12-13-incident-clock-tester-on-ours-f3f6171/) |
| 2026-12-13 | Local, PR #21 `5d9927b` (tester → own API) | [130 pass, 1 skip; code 977/1116, component 10/10, system 16/16, model 15/18](2026-12-13-tester-coverage-5d9927b/) |
| 2026-12-13 | Our deployment `aad7e53`, pre-window checks | [Our tester 131/131 (model 16/18); Team 13 tester 162 pass, 3 fail (PH5-2), 1 skip](2026-12-13-predeploy-check-aad7e53/) |
| 2026-12-13 | Local, fuzzing (Schemathesis + Hypothesis) | [Before fix (`aad7e53`): 43 server errors in 536 requests (NUL bytes). After fix: 3 seeds, 3,603 requests, 0 server errors, all checks pass](2026-12-13-fuzzing/) |
| 2026-12-14 | Our deployment `9f83518` (final) | [Our tester 131/131 (code 1008/1164, component 10/10, system 16/16, model 16/18); Team 13 tester 168 pass, 0 fail, 1 skip (AC-02 list)](2026-12-14-final-deploy-9f83518/) |

CI also runs the acceptance suite and an AC-16 smoke test (persistence across an app restart, reset, response time) against an app inside the CI job on every push. Those runs are regression checks, not recorded results.

## Phase 6 (2026-12-12)

See [the Phase 6 testing report](../phase6/mohit-testing-report.md) for the
independent testing work on branch `mohit-phase6`: regression coverage for the
two documented Phase 5 service issues (PH5-1, PH5-2, strict xfail), the tester
plugin now recording the tested revision from `X-App-Commit`, and
`scripts.summarize_results` producing counts/duration/revision evidence (now a
`*-summary.json` CI artifact per selection). Deployed and reciprocal results for the
final release are in the table above (2026-12-13); the final reset-window runs
in both directions are recorded separately when they complete.
