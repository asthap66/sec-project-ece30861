# Contract issues and open questions

Owner: Mohit. Record each decision, who agreed to it, and the date it was resolved.

Sources checked: the pod's common contract in *Phase 2 - Pod.pdf* and the user-supplied *Phase 2 - Pod.docx*: Q3.2 models, Q5.1 interface table, Q5.2 schemas, valid/invalid examples, and AC-01 to AC-16.

| # | Issue | Status | Decision |
| --- | --- | --- | --- |
| 1 | Obtain the instructor-provided OpenAPI spec, confirm its version, and check how it relates to the Phase 2 common contract. | Decided (team) | No instructor OpenAPI file could be found. Team decision (Astha, Mohit; 2026-10-16): build and test against the Phase 2 pod specification v1.0 (Q1.3; Q5 common JSON API). If an instructor OpenAPI file turns up, compare it with Q5 and record the differences here. |
| 2 | Phase 2 AC-02 mentions listing incidents, but the Phase 2 interface table omits `GET /incidents`. Does the route exist? | Confirmed conflict; proposal awaiting pod agreement | AC-02 uses listing; Q5.1 omits a list route. See [Issue 2](#issue-2-get-incidents) below. No extra endpoint added. |
| 3 | Agree exact field length limits (and the whitespace policy) for incident and evidence fields. | Open | Q5.2 explicitly leaves title/description maximum lengths to team agreement; no numeric limits are provided. Existing nonblank checks preserve submitted text. Integration now reuses shared provisional storage limits (title 200, description 5000, reporterName/source 500) so oversized inputs return 400; these numbers are not pod-approved and need coordinated config/schema/migration review. |
| 4 | Confirm error response formats, and the precedence between validation and authentication failures (e.g. invalid body with a missing API key). | Resolved by the spec | Q3.2 Model 4: authentication, endpoint/method, incident existence, body validation, workflow state. Q5 requires error/message JSON; REQ-02 and Model 4 require the bad field name for 400. Feature routes now use shared authentication/error infrastructure and check evidence parent existence before parsing the body. Real-app tests exercise authentication-first ordering with an injected repository; PostgreSQL execution remains unverified locally. Exact incident/evidence error codes are not enumerated. |
| 5 | May the system `POST /test/setup` omit the `setup` field? | Open; coordinate with Mohit and the pod | The student-facing testing-interface specification, System section, page 5, shows `setup: {}` when no starting data is needed, but does not explicitly define the response if the field is omitted. The current system accepts an explicit empty object or an omitted field, defaulting the latter to `{}`; a completely missing request body returns 400. OpenAPI describes this implemented behavior. Agree whether omission is permitted before changing the interface or its tests. |

These are observations from the supplied specification, not newly negotiated pod
decisions. For Phase 3 only incident/evidence operations are implemented; Q6.1
retains database, auth, reset, deployment, and persistence verification obligations.

Model 2 uses internal `reported_by` while Q5 uses public `reporterName`; the shared ORM and API both use reporter_name, mapped to reporterName in JSON. `created_at` is internal and is absent
from Q5 incident retrieval JSON. Later-phase document discrepancies (including
2025 acceptance dates versus the Model 3 2026–2027 holiday list) need agreement
before deadline work; no deadline functionality is implemented here.

## Issue 2: GET /incidents

**Evidence (Phase 2 - Pod.pdf):**

- AC-02's action is "POST each one, then **list all incidents**". Its expected result says "the incident **count is unchanged**".
- AC-16's action is "Restart the service and **GET the incidents**". Its expected result says "All 100 incidents remain after the restart" and "**no incidents remain** after the reset".
- The Q5.1 interface table defines only `GET /health`, `POST /incidents`, `GET /incidents/{incidentId}` (and its sub-resources), and `POST /reset`. There is no collection `GET /incidents`.

Without a list route, neither AC-02's "count unchanged" check nor AC-16's "no incidents remain" check can be automated. This is a gap in a contract both teams share, so one team can't settle it alone.

**Proposed resolution (needs agreement from the pod and the other team):**

Add `GET /incidents` to the common contract:

- It requires `X-API-Key` and returns 401 otherwise.
- It returns `200 OK` with a JSON array of Incident objects, each with the same shape as `GET /incidents/{incidentId}`.
- After `POST /reset`, it returns an empty array.

That is the smallest addition that makes AC-02 and AC-16 testable as written. Ordering, pagination, and filters stay out of scope unless the pod asks for them.

**Fallback if the pod declines:** change AC-02 to check that each rejected POST returns 400 naming the bad field, without the count check. Change AC-16 to re-GET each of the 100 IDs it created before the restart, and confirm with 404s after the reset. Either way, the acceptance tests won't call `GET /incidents` until this row is marked agreed.

**Decision:** _pending. Record who agreed and the date._


## Phase 4 source review (2026-11-01)

The original pod v1.0 PDF, team design PDF and student-facing testing-interface
PDF have now been supplied and reviewed. See [the contract review](phase4/contract-review.md)
for exact resolutions and remaining questions. NOT_MATERIAL, the ordinary
NOT_MATERIAL-to-MATERIAL transition, full decision detail fields and the Eastern
date boundary are now source-confirmed. The course PDF supplies the tester
OpenAPI starter (0.4.2), not a separate domain OpenAPI. Remaining pod agreement
is needed for the 2025 calendar-list mismatch, general businessDays edges,
NOT_APPLICABLE businessDays, future as_of, duplicate evidence IDs, text limits,
and determination equal to discovery. Filing representation differences remain
Phase 5 work. No new shared rules were negotiated by this source review.

## Phase 5 review (2026-11-21)

The checked-in `origin/integration` OpenAPI generated by `app.openapi()` has
no correction, filing or timeline paths. No separate final Phase 5 domain
OpenAPI file is present. The course tester OpenAPI starter described in the
Phase 4 source review is for `/test/*`; it does not settle the domain schemas.
Astha's final route/schema handoff and the pod's shared contract decision are
still needed before Mohit's route-level acceptance assertions can be fixed.

Unresolved questions for the handoff: correction request fields and identity;
whether it references a replaced decision ID; filing metadata and the
`filedAt`/`accessionNumber` versus `filing_date`/`filed_by` discrepancy;
duplicate filing status/error; correction after filing; timeline event shape,
ordering and timestamp provenance; and whether reset can preserve unrelated
records. See [the Phase 5 model review](phase5/contract-and-model-review.md).
No answer is inferred from the current implementation.

Astha's API merge `5e97de8` and `docs/phase5/astha-api-handoff.md` now define
the Q5.1/Q5.2 request/response shapes and register all three routes. The
routes return 503 pending Srihari's adapter. The questions above remain open;
the API handoff lists their present provisional behavior. Mohit's new HTTP
acceptance suite is kept on a feature branch until the adapter is integrated.

Srihari's persistence merge `9e32887` now connects the adapter and migration
0004. The 503 note is historical. His handoff records a passing 34-case local
trial of Mohit's acceptance branch and identifies two additional open service
questions: deadline-status after filing and whether pre-determination/future
filing timestamps should be rejected. These need pod decisions, not assertions
invented from the current implementation.

## Phase 6 review (2026-12-12)

**Phase 6 pod-approved clarification and implementation:** PH5-1 and PH5-2
are implemented locally. A currently FILED incident has deadline status
`NOT_APPLICABLE`, null deadline and zero business days for every valid `as_of`,
including historical times; incident detail retains the original deadline and
filing classification. Filing `filedAt` must be at or after the current
materiality determination and no later than the application clock, compared as
instants; violations return 400 identifying `filedAt` without a write. These
are clarifications approved by the pod, not explicit Phase 2 requirements.
The table below records the original findings; deployed and reciprocal
verification of the implementation remains outstanding.

Historical finding, before the Phase 6 clarification: the two service questions were reproduced black-box against the
integrated adapter and tracked as PH5-1 and PH5-2 with regression tests
(`tests/acceptance/test_phase5_known_issues.py`, strict xfail). Neither changes
production behavior; both wait on a pod decision.

| ID | Issue | Owner | Status | Decision needed | Rerun on fix |
| --- | --- | --- | --- | --- | --- |
| PH5-1 | `GET /incidents/{id}/deadline-status` returns `OVERDUE` for an incident filed ON_TIME after its deadline, because `DecisionService.deadline_status` ignores the filing. Reproduced: filed ON_TIME, `as_of` 2025-12-01 → `OVERDUE`, businessDays 38, while detail is `FILED`. | Astha / pod | Open; captured as xfail PH5-1 | What a FILED incident reports: NOT_APPLICABLE or a filed-specific state. The test only asserts OVERDUE is wrong until this is set. | Deployed Phase 5 acceptance; any cross-team run touching filing. |
| PH5-2 | A filing dated before the decision's `determinedAt` is accepted as ON_TIME (filed 2025-09-10, decided 2025-09-29 → 201 ON_TIME). No filing-time sanity check. A future `filedAt` past 2025–2027 is already 400 `DATE_OUT_OF_RANGE` from the calendar, not a filing check. | Astha / pod | Open; captured as xfail PH5-2 | Whether a pre-determination `filedAt` is a 400 naming `filedAt`, with no filing recorded. | Deployed Phase 5 acceptance; any cross-team run touching filing. |

No Phase 5 deployment, deployed run, reciprocal run, coverage value, final
revision, or reset window was provided for Phase 6. Those remain owned by
Srihari and the pod.
