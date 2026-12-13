# Design requirements and their tests (model coverage)

Version: **design-requirements v1 (2026-12-13)**. Owner: Srihari.

The course spec (Cross-team Testing Interface, "Coverage fields") asks the
tester, when it tests **our own system**, to report `coverage.model`: total =
the design requirements the team lists for this milestone, covered = how many
of them the suite evaluated. This page is that list and its mapping to tests.
It is not reported for other teams' systems.

Each requirement is a rule our models state about the design, taken from the
model it cites. A requirement counts as **evaluated** when at least one of its
acceptance tests ran (passed or failed) in the session; a skipped test does not
count. Coverage says what was checked, not whether it passed: results are in
the report's `results`.

The mapping is code in `tester/coverage_defs.py` (`DESIGN_REQUIREMENTS`);
`tests/tester/test_coverage_defs.py` fails if this table and the code disagree
or a mapped test no longer exists.

| ID | Design requirement | Source model | Acceptance tests |
| --- | --- | --- | --- |
| DR-01 | Incidents and evidence are append-only: no edit or delete route | Phase 4 storage model, rules table | `test_stored_incident_cannot_be_edited_or_deleted` |
| DR-02 | Evidence belongs to one incident; a decision or correction may cite only its own incident's evidence (composite foreign keys) | Phase 4 storage model; Phase 5 ER diagram | `test_ac04_evidence_is_not_shared_between_incidents`, `test_ac06_invalid_references_and_future`, `test_ac08_foreign_evidence_cannot_support_correction` |
| DR-03 | Corrections never overwrite: a correction is a new decision row and the original stays in history | Phase 5 storage model, rules table | `test_ac08_correction_retains_original_decision`, `test_ac15_second_ordinary_decision_preserves_original` |
| DR-04 | History is one chain: a correction must name the current decision | Phase 5 storage model; state machine note | `test_ac08_stale_correction_reference_is_rejected` |
| DR-05 | A rejected write leaves no observable change (one transaction per write) | Phase 4 and 5 write-transaction sequence models | `test_ac06_invalid_decision_no_observable_write`, `test_ac08_invalid_correction_preserves_state`, `test_ac08_missing_correction_field_preserves_state`, `test_invalid_evidence_is_rejected_and_not_attached` |
| DR-06 | Incident state machine: NOT_MATERIAL can become MATERIAL; filing needs a MATERIAL decision; FILED is terminal (409) | Phase 5 incident state machine | `test_ac15_material_decision_after_not_material`, `test_ac15_filing_requires_material_decision`, `test_ac15_correction_after_filing_is_conflict` |
| DR-07 | One filing per incident (unique `filings.incident_id`) | Phase 5 storage model, rules table | `test_ac15_duplicate_filing_is_conflict` |
| DR-08 | A recorded filing never changes; a FILED incident's deadline status is NOT_APPLICABLE while detail keeps the deadline and ON_TIME/LATE (PH5-1) | Phase 5 storage model; state machine (Phase 6 clarification) | `test_ac11_filing_boundary_and_stored_detail`, `test_ph5_1_filed_on_time_incident_is_not_overdue`, `test_ph5_regression_filed_late_still_reports_stored_result` |
| DR-09 | A filing dated before the determination or in the future is rejected with no write (PH5-2) | Phase 5 filing write transaction (Phase 6 clarification) | `test_ph5_2_filing_before_determination_is_rejected` |
| DR-10 | Deadline: day 0 is the Eastern date of `determinedAt`; the fourth business day after it; US federal holidays 2025-2027; PENDING through 23:59:59 Eastern on the due date | Phase 4 deadline model | `test_ac09_material_decision_calendar`, `test_ac11_eastern_due_date_boundary`, `test_ac11_model3_business_days`, `test_ac11_deadline_status_without_filing` |
| DR-11 | Status and deadline are derived on read, never stored: no decision or NOT_MATERIAL is NOT_APPLICABLE | Phase 4 storage model; deadline model | `test_ac06_not_material_has_no_applicable_deadline` |
| DR-12 | Timeline lists every event, ordered by server recording time, never by user-entered times | Phase 5 timeline read model | `test_ac12_timeline_complete_ordered_and_recording_timestamps`, `test_ac12_empty_timeline_and_unknown_incident`, `test_ac13_evidence_summary` |
| DR-13 | Request validation order (pod Model 4): authentication, route, incident existence, then body | Phase 5 validation-order table | `test_ac03_unknown_id_get_and_post_return_404`, `test_ac08_unknown_incident_correction_is_404`, `test_ac11_unknown_incident_filing_is_404` |
| DR-14 | Every project route except `/health` needs the API key; errors use `{error, message}` | Phase 4 deployment model | `test_ac14_phase4_authentication`, `test_ac14_phase5_routes_require_key`, `test_authenticated_route_rejects_bad_key`, `test_401_uses_error_format`, `test_health_is_public` |
| DR-15 | Reset removes all project data and IDs restart at 001 | Phase 5 storage model, rules table | `test_ac16_reset_removes_decided_incident`, `test_reset_succeeds_and_is_repeatable`, `test_reset_requires_key` |
| DR-16 | The deployed service is served only over HTTPS | Phase 4/5 deployment model | `test_deployment_uses_https` (skipped against a local HTTP target) |
| DR-17 | Data persists across app restarts and new revisions (Cloud SQL) | Phase 4/5 deployment model | none in this suite: checked by `scripts/check_persistence.py` (AC-16) |
| DR-18 | A duplicate, weekend or out-of-range holiday entry stops the app at start | Phase 4 deadline model | none in this suite: unit tests only (`tests/unit/test_deadline_calendar.py`) |

Total: 18 design requirements. Against our own deployed system the suite can
evaluate DR-01 to DR-16 (16 of 18); DR-17 and DR-18 are checked elsewhere and
are reported as not covered by this suite, rather than counted.
