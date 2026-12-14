# Phase 5 storage, workflow and deployment models

Owner: Srihari; reviewers Astha (state machine, routes), Mohit (test mapping).
Describes the system **as delivered** at `integration` `edb3573`, deployed as
Cloud Run revision `incident-api-00010-srt` (2026-11-23T01:09:57Z). Every
table, column, transition and component below exists in `app/models.py`,
`migrations/versions/0004_filings_and_corrections.py`,
`app/services/phase5_store.py`, `app/services/phase5.py`,
`app/services/decisions.py`, `app/routes/phase5.py` or the Cloud Run setup.
Updates the Phase 4 models in [phase4-storage-deployment.md](phase4-storage-deployment.md)
and [phase4-decisions.md](phase4-decisions.md); what changed is listed under each model.

## 1. Database (PostgreSQL 16, Alembic head `0004`)

Changed from Phase 4: new `filings` table; `decisions.corrects_decision_id`;
recording times default to `clock_timestamp()` instead of `now()`; reset also
truncates `filings`.

```mermaid
erDiagram
    incidents ||--o{ evidence : "has (FK incident_id, RESTRICT)"
    incidents ||--o{ decisions : "has (FK incident_id, RESTRICT)"
    incidents ||--o| filings : "filed once (FK incident_id UNIQUE, RESTRICT)"
    decisions ||--|{ decision_evidence : "cites (FK decision_id+incident_id)"
    evidence ||--o{ decision_evidence : "cited by (FK evidence_id+incident_id)"
    decisions |o--o| decisions : "corrects (FK corrects_decision_id+incident_id, UNIQUE)"

    incidents {
        bigint id PK
        varchar public_id UK "computed INC-001"
        varchar title
        varchar description
        timestamptz discovered_at "user supplied"
        varchar reporter_name
        varchar status "Phase 3 column; not updated, API status is derived"
        timestamptz created_at "server clock_timestamp()"
    }
    evidence {
        bigint id PK
        varchar public_id UK "computed EVD-001"
        bigint incident_id FK
        varchar category "CHECK 4 values"
        text summary
        varchar source
        timestamptz collected_at "user supplied"
        timestamptz recorded_at "server clock_timestamp()"
    }
    decisions {
        bigint id PK "recording order"
        varchar public_id UK "computed DEC-001"
        bigint incident_id FK
        varchar decision "CHECK MATERIAL or NOT_MATERIAL"
        timestamptz determined_at "user supplied"
        text decided_by
        text rationale
        bigint corrects_decision_id UK "NULL = original; else the replaced decision"
        timestamptz recorded_at "server clock_timestamp()"
    }
    decision_evidence {
        bigint decision_id PK "with position"
        int position PK "order in evidenceIds"
        bigint incident_id "must match both parents"
        bigint evidence_id FK
    }
    filings {
        bigint id PK
        varchar public_id UK "computed FIL-001"
        bigint incident_id FK "UNIQUE: one filing per incident"
        timestamptz filed_at "user supplied (filedAt)"
        text accession_number "CHECK not blank"
        varchar timeliness "CHECK ON_TIME or LATE, stored as classified"
        int business_days_late "CHECK >= 0"
        timestamptz recorded_at "server clock_timestamp()"
    }
```

| Rule | How the database or code enforces it |
| --- | --- |
| Corrections never overwrite (REQ-07) | A correction is a new `decisions` row; nothing is updated or deleted. FKs are `ON DELETE RESTRICT`; only `/reset` and `/test/setup` (TRUNCATE) remove rows |
| History is one chain | `corrects_decision_id` is UNIQUE (a decision is superseded at most once) and a composite FK with `incident_id` (same incident only); CHECK it is not the row itself |
| Current decision | Newest `decisions.id` for the incident (recording order), so the latest correction is current |
| One filing per incident | `filings.incident_id` UNIQUE: a second filing fails in the database even if two requests race |
| Filing makes the incident FILED | Status is derived on read: a filing row means FILED; no status column is written |
| Recorded filing never changes | `timeliness` and `business_days_late` are stored as classified at filing time |
| Recording order is trustworthy | `clock_timestamp()` is the insert time; `now()` (Phase 4) was transaction start, which a write waiting on the incident lock could get earlier than the write it waited behind |
| Reset (REQ-14) | `TRUNCATE filings, decision_evidence, decisions, evidence, incidents RESTART IDENTITY`: all project data, IDs restart at 001 |

## 2. Incident state machine (as implemented)

Phase 6 pod clarification: currently FILED has no outstanding deadline status
(`NOT_APPLICABLE`, null deadline, zero business days), independent of `as_of`.
The current decision deadline and recorded filing remain available in detail.

Changed from Phase 4: adds corrections and the FILED state; FILED is terminal.
Status is never stored; `decision_status()` derives it from the current decision
and the filing.

```mermaid
stateDiagram-v2
    [*] --> OPEN: create incident
    OPEN --> NOT_MATERIAL: decision NOT_MATERIAL
    OPEN --> MATERIAL_PENDING_FILING: decision MATERIAL
    NOT_MATERIAL --> NOT_MATERIAL: decision or correction NOT_MATERIAL
    NOT_MATERIAL --> MATERIAL_PENDING_FILING: decision or correction MATERIAL
    MATERIAL_PENDING_FILING --> MATERIAL_PENDING_FILING: correction MATERIAL (new deadline)
    MATERIAL_PENDING_FILING --> NOT_MATERIAL: correction NOT_MATERIAL
    MATERIAL_PENDING_FILING --> FILED: filing (classified ON_TIME or LATE)
    FILED --> [*]
    note right of OPEN
        correction with no current decision: 400
        filing: 409
    end note
    note right of MATERIAL_PENDING_FILING
        ordinary decision: 409
    end note
    note right of FILED
        decision, correction, filing: 409
    end note
```

A correction must name the current decision in `correctsDecisionId`; any other
value is 400 `INVALID_CORRECTS_DECISION_ID` (pod has not fixed 400 vs 409).

## 3. Correction and filing write transaction

Changed from Phase 4: same lock-validate-append-commit pattern, now in
`SQLAlchemyPhase5Repository`, with two new append operations. The route
checks the incident before parsing the body; the transaction then locks and
revalidates the incident and workflow state before writing (see section 5).

```mermaid
sequenceDiagram
    participant Client
    participant Auth as API-key middleware
    participant Route as Phase 5 route
    participant S as Phase5Service (Astha)
    participant R as SQLAlchemyPhase5Repository
    participant C as DeadlineCalendar
    participant DB as PostgreSQL
    Client->>Auth: POST corrections or filing + X-API-Key
    Auth->>Route: authenticated (else 401)
    Route->>S: get incident (404 if absent)
    Route->>Route: parse body (400 if invalid)
    Route->>S: correct_decision / record_filing
    S->>R: transaction(incidentId)
    R->>DB: ROLLBACK, then SELECT incident FOR UPDATE
    alt incident missing
        R-->>Client: 404 NOT_FOUND
    end
    R->>DB: SELECT evidence, newest decision + links, filing
    R-->>S: locked snapshot
    S->>S: state check (409), current decision / time / evidence (400)
    alt correction
        opt corrected to MATERIAL
            S->>C: calculate_deadline(determinedAt)
        end
        S->>R: append_correction: INSERT decisions (corrects_decision_id) + links
    else filing
        S->>S: validate filedAt against current determinedAt and server clock (400)
        S->>C: deadline + describe_deadline(filedAt)
        C-->>S: ON_TIME or LATE, business days (400 if outside 2025-2027)
        S->>R: append_filing: INSERT filings
    end
    S-->>R: leave context
    R->>DB: COMMIT (any exception: ROLLBACK, nothing written)
    S-->>Client: 201 DecisionCreated / FilingCreated
```

## 4. Timeline read

New in Phase 5.

```mermaid
sequenceDiagram
    participant Client
    participant R as SQLAlchemyPhase5Repository
    participant DB as PostgreSQL
    Client->>R: GET /incidents/{id}/timeline (after auth)
    R->>DB: SELECT incident FOR SHARE (waits for a write in progress, blocks new writes)
    alt incident missing
        R-->>Client: 404 NOT_FOUND
    end
    R->>DB: SELECT evidence, decisions, filing of the incident
    R->>R: events sorted by recorded_at, then kind, then row id
    R->>R: evidenceCounts by category, days from discoveredAt to current determinedAt
    R->>DB: ROLLBACK (release the shared lock, nothing written)
    R-->>Client: 200 incidentId, events, evidenceCounts, discoveryToDeterminationDays
```

| Field | Rule as implemented |
| --- | --- |
| `eventType` | INCIDENT_CREATED, EVIDENCE_ADDED, DECISION_RECORDED (original or ordinary decision), DECISION_CORRECTED (row with `corrects_decision_id`), FILING_RECORDED |
| Order | Server recording time only; user-entered `determinedAt`/`collectedAt`/`filedAt` never reorder events |
| `discoveryToDeterminationDays` | Whole Eastern calendar days from discovery to the current decision's determination; `null` with no decision. Phase 6 (PR #22): matches the pod spec's AC-13 (Sep 22 -> Sep 29, 2025 = 7) and the other pod's tester; replaced the provisional exact-days rule |

## 5. Request validation order (Phase 2 Model 4) vs implementation

| Route | Order implemented | Matches Model 4 (auth, route, incident, body, state)? |
| --- | --- | --- |
| `POST /incidents/{id}/evidence`, `POST /incidents/{id}/decisions` | auth, incident, body, state | Yes |
| `POST /incidents/{id}/corrections`, `POST /incidents/{id}/filing` | auth, route/method, incident, body, transactional revalidation and state | Yes; unknown incident precedes malformed body (fixed in `01b1223`) |
| `GET /incidents/{id}/timeline` | auth, incident | Yes (no body) |

## 6. Deployment (unchanged architecture; Phase 6 final values)

Final release `9f83518` (deployed 2026-12-14 01:34 UTC), same architecture as below.

| Item | Value (observed 2026-12-13) |
| --- | --- |
| API | `incident-api`, revision `incident-api-00013-nj8` (created 2026-12-14 01:34:08 UTC), image `api:9f83518`, `X-App-Commit: 9f83518`; security headers on every response |
| Tester | `incident-tester`, revision `incident-tester-00011-pzd` (2026-12-14 01:35:32 UTC), image `tester:9f83518`, `OWN_TARGETS` set so own-system reports include `coverage.model` |
| Schema | Alembic head `0004`, unchanged since Phase 5; `alembic upgrade head` runs at container start (2026-12-14 01:34:23 UTC, no-op) |
| Backups | Cloud SQL automated daily backups enabled 2026-12-13 (7 kept); on-demand restore point `1797210641047` |
| Monitoring (added Phase 6) | Uptime check on `/health` every minute from 3 regions; alerts: service down, 5xx > 5% over 5 min, p95 > 1 s over 5 min; dashboard "incident-api health" (request rate by status, p50/p95/p99, Cloud Run CPU, Cloud SQL CPU and connections). The p95 alert fired during the 2026-12-10 load test |
| Limits | 1 vCPU, 512 MiB, min = max = 1, concurrency 80, request timeout 300 s; app pool 15 connections; db-f1-micro (25 connections), 10 GB SSD |

### Phase 5 values (historical)



The Phase 4 deployment diagram (section 4 of
[phase4-storage-deployment.md](phase4-storage-deployment.md)) still holds:
two Cloud Run services (min = max = 1), Cloud SQL PostgreSQL 16, Secret
Manager, Artifact Registry, Cloud Build, Cloud Logging. Phase 5 values:

| Item | Value (observed 2026-11-23) |
| --- | --- |
| API | `incident-api`, revision `incident-api-00010-srt`, image `api:edb3573`, `X-App-Commit: edb3573` |
| Tester | `incident-tester`, revision `incident-tester-00007-cth`, image `tester:edb3573` |
| Schema | `alembic upgrade head` at container start; log `Running upgrade 0003 -> 0004` at 2026-11-23T01:10:08Z |
| Database | Cloud SQL `incident-db`, POSTGRES_16, db-f1-micro; automatic backups **off** |
