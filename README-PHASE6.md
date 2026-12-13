# ECE 30861 SEC 8-K Project
# Phase 6 Final Delivery and Autograding Work Plan

Team: Astha, Srihari, and Mohit
Repository: sec-project-ece30861
Phase: Phase 6 Final Delivery and Autograding

## Phase 6 objective

Phase 6 is the final delivery and autograding phase. The team must keep the deployed API and automated tester available through December 18, 2026, while making sure the final system is correct, documented, reproducible, and ready for grading. The goal is to deliver one reviewed version of the system, verify it against the full test suite, preserve evidence of the deployed run, and complete the remaining project documentation and Gradescope answers.

The final version must remain deployable and testable. No one should make unreviewed changes directly to the final deployed version. All changes should be made on a branch, reviewed by the team, merged into the agreed integration branch, tested, and then deployed from the reviewed commit.

## Shared working rules

1. Work from the latest `integration` branch before starting a task.
2. Use a separate branch for implementation or documentation changes.
3. Do not commit API keys, passwords, tokens, private URLs, or other secrets.
4. Record the exact commit SHA and deployed revision for every final test run.
5. Keep the deployed API and tester running through December 18, 2026 for autograding.
6. Preserve raw test reports, test counts, failure classifications, and timestamps.
7. Do not claim that a test passed when it was skipped, blocked, or unresolved.
8. Before merging, run the appropriate unit, database, acceptance, regression, lint, formatting, and type checks.
9. Review the final OpenAPI document and the project documentation against the deployed implementation.
10. Every teammate must write and verify their own GenAI-use answer for Q8.1.

## Astha: API implementation and contract correctness

Astha owns the application routes, request validation, response behavior, and conformance with the shared interface. Her work should make the final service behave consistently for normal requests, invalid requests, unknown incidents, authentication failures, and state conflicts.

### Engineering responsibilities

- Review every Phase 4 and Phase 5 route against the shared contract and generated OpenAPI document.
- Confirm that the materiality decision, current-decision, deadline, correction, and filing routes use the expected status codes and response bodies.
- Fix validation-order behavior where the contract requires an unknown incident to return 404 before validating the request body.
- Fix the filed-incident deadline-status behavior so the agreed result is returned after filing.
- Confirm the final behavior for invalid timestamps, invalid evidence references, duplicate evidence IDs, invalid states, and repeated decisions.
- Confirm authentication and authorization behavior for every protected route.
- Preserve the rule that the system records human decisions and never automatically decides materiality from evidence.
- Update route-level error responses and OpenAPI descriptions if implementation behavior changed.
- Add or update regression tests for every corrected API behavior.
- Review the other pod's findings and agree with Srihari on the final interpretation of any specification ambiguity.
- Provide Mohit with the final route list, known deviations, corrected behavior, and test names for the Gradescope answers.

### Astha's implementation checklist

- [ ] Pull the current integration branch.
- [ ] Review all API routes and generated OpenAPI responses.
- [ ] Resolve unknown-incident validation precedence.
- [ ] Resolve filed deadline-status behavior.
- [ ] Add regression tests for each fix.
- [ ] Run API, acceptance, and regression checks.
- [ ] Open a reviewable pull request or provide the commit for integration.
- [ ] Confirm the final API commit and deployed revision.
- [ ] Review Q1, Q3, Q4, Q6.2, and Q7 claims before submission.

## Srihari: persistence, deployment, and operations

Srihari owns the database and persistence behavior, migrations, calendar calculations, deployment, service availability, and operational evidence. His work should ensure that the final service survives restarts, uses the correct schema, calculates deadlines consistently, and remains online for autograding.

### Engineering responsibilities

- Verify the final database schema and migration history, including the Phase 5 migration.
- Confirm that decisions, corrections, filings, evidence, and audit information persist correctly across application restarts.
- Verify reset behavior and ensure test data can be removed without leaving stale records.
- Review transaction boundaries, locking, and concurrent-write behavior.
- Resolve or document the Saturday-after-Friday deadline counting rule with the other pod.
- Resolve or document the timeline duration rule, including whether the result uses elapsed instants or whole Eastern calendar days.
- Confirm the approved holiday-list version and the Eastern Time boundary behavior.
- Deploy the final reviewed integration commit to the agreed hosting platform and region.
- Record the API URL, tester URL, deployment timestamps, commit SHA, and Cloud Run or hosting revision identifiers.
- Verify `/health` and `/openapi.json` after deployment.
- Keep the API and tester running through December 18, 2026.
- Monitor service availability, logs, errors, latency, and database connectivity during the autograding period.
- Provide the final operational evidence and model locations for the Gradescope answers.

### Srihari's deployment checklist

- [ ] Confirm the final integration commit.
- [ ] Apply and verify database migrations.
- [ ] Run persistence, restart, reset, and performance checks.
- [ ] Confirm holiday-list version and calendar behavior.
- [ ] Resolve or record the two open specification questions.
- [ ] Deploy the final API and tester.
- [ ] Record exact revisions, timestamps, URLs, and health responses.
- [ ] Keep both services available through December 18, 2026.
- [ ] Provide Q2, Q5, and Q7 evidence to the team.

## Mohit: automated testing, CI, deployed validation, and evidence

Mohit owns the automated test suite, CI validation, deployed test execution, cross-team testing, failure classification, specification issue tracking, and testing portions of the final documentation.

### Engineering responsibilities

- Maintain the full Phase 3, Phase 4, and Phase 5 automated test suites.
- Add final-phase regression tests for any API or persistence fixes made by Astha or Srihari.
- Verify both success paths and failure paths for every core operation.
- Keep independent fixtures and expected values so tests do not simply reuse production implementation logic.
- Run collection, unit, database, acceptance, API, tester, lint, formatting, type, and whitespace checks.
- Confirm the CI workflow runs the final tests and preserves JUnit, JSONL, coverage, and deployment evidence.
- Run the full deployed suite against the final API after deployment.
- Record run date and time, API and tester revisions, test counts, failures, skips, errors, duration, and coverage.
- Classify every nonpassing case as a system defect, test defect, specification issue, or environment issue.
- Coordinate any authorized reciprocal test window with the other pod.
- Save raw reports and a concise summary for the final documentation.
- Update the specification-issues document with owners, decisions, deadlines, and rerun requirements.
- Verify the class registry and project documentation contain the final URLs and tester instructions.
- Prepare the testing, cross-team, and references answers for Gradescope.

### Mohit's testing checklist

- [ ] Pull the final integration commit.
- [ ] Run the complete local suite and record results.
- [ ] Run static checks and verify CI status.
- [ ] Run the full suite against the final deployed API.
- [ ] Preserve raw deployed reports and coverage output.
- [ ] Run reciprocal testing if an authorized reset window is available.
- [ ] Classify every failure honestly and assign an owner.
- [ ] Verify the final API/tester revisions and timestamps.
- [ ] Complete Q4.1 through Q4.5, Q6.1, Q6.2, and Q9.
- [ ] Review the complete document for unsupported claims before submission.

## Shared integration sequence

### 1. Freeze the intended final scope

Astha, Srihari, and Mohit agree on the final commit range, the required functionality, remaining limitations, and any specification decisions that must be recorded. The team should identify which issues are fixed in Phase 6 and which remain documented limitations.

### 2. Implement and review changes

Astha implements API changes, Srihari implements persistence or deployment changes, and Mohit updates tests and evidence. Each change is reviewed by at least one other teammate before integration.

### 3. Run local validation

Run the full non-acceptance suite, database tests, acceptance tests, tester and fixture tests, lint, formatting, type checks, and any required security or dependency checks. Investigate failures instead of hiding them with broad skips.

### 4. Deploy the reviewed commit

Srihari deploys only the reviewed integration commit. Record the exact source SHA, deployed revision, deployment timestamp, API URL, tester URL, health response, and OpenAPI response.

### 5. Run deployed validation

Mohit runs the full tester against the deployed API. Store the raw setup, run, report, JUnit, JSONL, and coverage artifacts. If reciprocal testing is required, agree on a written reset window and run one direction at a time.

### 6. Update documentation and registry

Update the team documentation, models, interface description, known limitations, test instructions, and class registry. Verify that every URL works and that instructions are sufficient for a grader to run the tester.

### 7. Final review and submission

All three teammates review the final answers. Each person confirms their own contribution and Q8.1 paragraph. Astha submits only after the final document, PDF or model artifact, registry entry, deployed evidence, and question answers are complete.

## Gradescope question ownership

The question split below assigns a primary writer. Everyone should review the answers for technical accuracy, but the primary owner is responsible for collecting evidence and drafting the response.

### Astha: primary questions

- **Q1.1 Increment description:** Describe the delivered functionality, users, regulatory obligation, and each requirement's status and acceptance criteria.
- **Q1.2 Comparison with the Phase 2 plan:** Compare planned and delivered work, including approved scope changes.
- **Q2.2 Registry and team documentation:** Confirm registry location, documentation location, and update dates.
- **Q3.1 Operation status:** List every common-interface operation, requirements, implementation status, success behavior, and error behavior.
- **Q3.2 Contract changes and pod communication:** State the contract version, changes, agreement date/channel, deviations, and resolution plan.
- **Q7.1 What changed and what remains incomplete:** Summarize delivered work and incomplete requirements using REQ and AC identifiers.
- **Q7.3 Adjustments to the next phase milestone:** Explain sequencing, risks, and changes to the planned milestone.

Astha also reviews API-related portions of Q4.1, Q4.5, and Q6.2.

### Srihari: primary questions

- **Q2.1 Deployed web service:** Describe hosting platform, region, runtime, source commit or tag, release process, availability, cost, rate limits, and restrictions.
- **Q2.3 Operational experience and observability:** Describe persistence, reset, secrets, credentials, logs, metrics, and provide an operational excerpt.
- **Q5.1 Model updates:** Identify changed models and provide the final state, data, transaction, deadline, and deployment diagrams.
- **Q5.2 Model-implementation consistency:** Explain how the models were checked against the implementation and document at least one resolved divergence.
- **Q7.2 Known limitations and defects:** List each limitation with ID, affected operation or requirement, severity, workaround, and target phase.

Srihari must provide the final deployed API and tester revisions, timestamps, health output, and model locations used in Q2, Q4.1, Q4.5, and Q5.

### Mohit: primary questions

- **Q4.1 Test runner and execution instructions:** Provide the base URL override, response received, OpenAPI conformance result, and known deviations.
- **Q4.2 Tests for new functionality:** Map each acceptance criterion to automated test names or IDs, test type, status, and trustworthy oracle.
- **Q4.3 Regression and static checks:** Explain regression prevention and link the final CI run.
- **Q4.4 Static checks:** List lint, formatting, type, security, dependency, and contract checks, when they run, and whether they block merges or deployments.
- **Q4.5 Test results against the deployed system:** Report the final deployed run, exact version, counts, duration, coverage, and classification of every failure or skip.
- **Q6.1 Cross-team test:** Report both directions, reset window, run/passed/failed/skipped counts, coverage, and owners for problems.
- **Q6.2 Specification issues discovered:** Describe ambiguities, effects, decisions, deadlines, and remaining reruns.
- **Q9 References:** Provide 5–8 relevant, numbered sources with URLs, versions or dates, and access dates.

Mohit should not claim full conformance if a failure, skip, unresolved contract issue, or unavailable direction remains.

### Individual question

- **Q8.1 Actual GenAI use:** Astha, Srihari, and Mohit each write their own paragraph. Each paragraph must cover tools and delegation, verification, a correction example, and adherence to or deviation from the agentic principles. Teammates should review the wording for accuracy, but no one should invent another person's use.

## Required final evidence package

The following evidence should be saved before submission:

- Final integration commit SHA.
- Final API deployment URL and revision.
- Final tester URL and revision.
- API and tester deployment timestamps.
- Successful health response and generated OpenAPI response.
- Full deployed test report with run, pass, fail, error, and skip counts.
- JUnit or JSONL report and coverage output.
- CI workflow link and final check status.
- Raw reciprocal reports if cross-team testing is required.
- Written reset-window authorization if shared data was reset.
- Database migration and restart/reset evidence.
- Updated models and project documentation.
- Updated class registry entry.
- Known limitations and open specification decisions.
- Final Gradescope answer document and any required PDF or model upload.

## Final definition of done

Phase 6 is ready for submission when:

- The final reviewed commit is integrated and reproducible.
- The API and tester are deployed and remain available through December 18, 2026.
- The full local and deployed test results are recorded.
- Every failure and skip has an honest classification and owner.
- Required reciprocal testing is completed or explicitly reported as unavailable.
- The registry, project documentation, models, and test instructions are updated.
- The final question answers match the evidence and do not claim unresolved work as complete.
- All three teammates have reviewed the final document.
- Each teammate has written and verified their own Q8.1 response.
