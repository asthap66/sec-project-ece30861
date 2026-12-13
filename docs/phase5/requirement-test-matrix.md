# Phase 5 requirement-to-test matrix

## Phase 6 pod-approved clarifications

| Requirement | Regression coverage | Verification |
| --- | --- | --- |
| REQ-10 / AC-11, PH5-1 | `test_filed_deadline_status_preserves_detail`, `test_filed_deadline_route_validation_and_auth`, `test_ph5_1_filed_on_time_incident_is_not_overdue` | Implemented; local service/route tests exercise the agreed result. Deployed acceptance remains pending. |
| REQ-11 / AC-11 and REQ-08 / AC-15, PH5-2 | `test_filing_time_rejection_preserves_state`, `test_filing_time_accepts_equal_instants_and_later`, `test_filing_checks_corrected_determination_and_state_first`, `test_filing_invalid_time_http_no_write`, `test_ph5_2_filing_before_determination_is_rejected` | Implemented; local service/route tests exercise the agreed validation. Deployed acceptance remains pending. |

Owner: Mohit. Reviewed against `README-PHASE5.md`, the Phase 4 source review,
the checked-in intra-pod specification, and generated OpenAPI from this branch.
Astha's API merge `5e97de8` adds correction, filing and timeline paths and
`docs/phase5/astha-api-handoff.md` documents their Q5.1/Q5.2 shapes. Srihari's
integration merge `9e32887` connects the PostgreSQL adapter. The course tester
OpenAPI starter mentioned in the Phase 4 review governs `/test/*`, not these
domain paths.

| Phase 5 obligation | Independent input or existing coverage | Status and next assertion |
| --- | --- | --- |
| Original and corrected decisions | `phase5_scenarios.json`; `test_ac08_correction_retains_original_decision` | HTTP test authored and reported passing in Srihari's trial merge; verify on final integration CI. |
| Invalid correction and unknown evidence/incident | `test_ac08_invalid_correction_preserves_state`, missing/foreign/stale/unknown tests | HTTP checks cover structured 400/404 and unchanged detail/history. Stale reference 400/409 remains contract-open. |
| Correction state transitions | `test_ac15_correction_after_filing_is_conflict` | HTTP check covers filed-state conflict and unchanged detail/history. |
| Filing eligibility and duplicate | `test_ac15_filing_requires_material_decision`, `test_ac15_duplicate_filing_is_conflict` | HTTP checks cover no-write behavior. Duplicate 409 follows current API design pending pod agreement. |
| Before, on and after deadline | Five fixed `filedAt` instants; `test_ac11_filing_boundary_and_stored_detail` | Fixture oracle validated; HTTP checks cover ON_TIME/LATE, businessDaysLate, FILED detail. |
| Malformed filing | `test_ac11_malformed_filing_is_rejected`, missing-field tests | HTTP checks cover 400 field errors and no write. |
| Timeline completeness and order | `test_ac12_timeline_complete_ordered_and_recording_timestamps`, empty/unknown test | HTTP checks cover all event types and IDs, UTC recording order, counts, retained correction and 404. Exact duration rounding remains open. |
| Authentication on new routes | `test_ac14_phase5_routes_require_key` | HTTP checks cover missing/wrong key and structured 401 on each route. |
| Unknown resource on new routes | Correction, filing and timeline unknown-ID tests | HTTP checks cover 404 with valid key. |
| Persistence across restart | `test_reset_and_restart_with_phase5_data`; Srihari's process-restart probe | Database-backed TestClient restart and separate uvicorn process restart reported passing in Srihari's handoff; rerun after final merge. |
| Reset isolation | `test_reset_and_restart_with_phase5_data`; `POST /reset` and `/test/setup` | All project records are removed per REQ-14; synthetic-only isolation conflicts with this and remains a pod decision. Shared-service reset needs a window. |
| Phase 3 and 4 regressions | Existing Phase 3 acceptance/unit/infrastructure suite; 45 Phase 4 HTTP cases | Retained unchanged; run against disposable PostgreSQL and local API after integration. |
| Generated OpenAPI | `test_phase5_openapi.py` | Four offline checks compare required fields, status codes, authentication and timeline labels against the handoff. |
| CI and tester reporting | `phase5` marker, explicit offline and HTTP selections, JUnit/JSONL | Both selections are blocking on integration after merge. Existing tester discovers acceptance files automatically. Phase 6 adds `scripts.summarize_results` (counts, duration, tested revision, xfail-vs-skip) and a `*-summary.json` CI artifact per selection. |
| Tested revision reporting | Target `X-App-Commit` header; tester pytest plugin | Phase 6: the plugin reads `X-App-Commit` from the target's `/health` and records it as `target_version` in the run JSONL; unreachable/missing is reported, not guessed. Covered by `tests/tester/test_plugin_revision.py`. |
| Documented Phase 5 service defects (PH5-1, PH5-2) | `test_phase5_known_issues.py`; `docs/contract-issues.md` | Phase 6: deadline-status-after-filing and pre-determination filing reproduced black-box and captured as strict xfail owned by Astha/pod; a non-xfail guard pins the stored LATE filing detail. Flip to failure on fix, then rerun deployed/cross-team filing tests. |
| Deployed and reciprocal cross-team testing | Existing tester and runbook | Await integrated deployment revision, target URLs/credentials, mutually agreed reset window; record actual raw and structured reports. |

The [integration CI run for `83d034d`](https://github.com/asthap66/sec-project-ece30861/actions/runs/44992995189)
passed the 34 Phase 5 HTTP cases, 42 Phase 5 fixture/OpenAPI/database checks,
45 Phase 4 HTTP cases, and 376 non-acceptance cases against disposable
PostgreSQL. Deployed and reciprocal cross-team evidence remains pending.
Contract choices above remain provisional; passing tests do not settle them.
