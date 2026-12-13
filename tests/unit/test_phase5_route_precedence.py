"""Model 4 precedence for REQ-06/AC-08 corrections and REQ-11/AC-11 filings."""

from collections.abc import Iterator
from copy import deepcopy
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.deadline_calendar import SHARED_CALENDAR
from app.main import create_app
from app.routes.decision_support import get_decision_service
from app.routes.phase5 import get_phase5_service
from app.schemas import DecisionCreate, EvidenceCreate, FilingCreate, IncidentCreate
from app.services.phase5 import Phase5Service
from tests.unit.test_phase5_feature import DECISION, Repository

KEY = {"X-API-Key": "phase5-unit-key"}
FILING = {"filedAt": "2025-10-03T12:00:00Z", "accessionNumber": "example"}
CORRECTION = {**DECISION, "correctsDecisionId": "DEC-001"}


@pytest.fixture
def phase5_http(
    monkeypatch: pytest.MonkeyPatch,
    incident_payload: dict[str, str],
    evidence_payload: dict[str, str],
) -> Iterator[tuple[TestClient, Repository, Phase5Service]]:
    monkeypatch.setenv("API_KEY", KEY["X-API-Key"])
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://localhost/test")
    get_settings.cache_clear()
    repo = Repository()
    repo.create_incident(IncidentCreate.model_validate(incident_payload))
    repo.add_evidence("INC-001", EvidenceCreate.model_validate(evidence_payload))
    service = Phase5Service(repo, SHARED_CALENDAR, clock=lambda: datetime(2026, 10, 1, tzinfo=UTC))
    app = create_app()
    app.dependency_overrides[get_phase5_service] = lambda: service
    app.dependency_overrides[get_decision_service] = lambda: service
    with TestClient(app) as client:
        yield client, repo, service
    get_settings.cache_clear()


def test_filed_deadline_route_validation_and_auth(
    phase5_http: tuple[TestClient, Repository, Phase5Service],
) -> None:
    client, _, service = phase5_http
    service.record_decision("INC-001", DecisionCreate.model_validate(DECISION))
    service.record_filing("INC-001", FilingCreate.model_validate(FILING))
    path = "/incidents/INC-001/deadline-status"
    assert client.get(path).status_code == 401
    assert client.get("/incidents/missing/deadline-status", headers=KEY).status_code == 404
    assert client.get(path, params={"as_of": "bad"}, headers=KEY).status_code == 400
    assert client.get(path, headers=KEY).json() == {
        "status": "NOT_APPLICABLE",
        "deadline": None,
        "businessDays": 0,
    }


def test_filing_invalid_time_http_no_write(
    phase5_http: tuple[TestClient, Repository, Phase5Service],
) -> None:
    client, repo, service = phase5_http
    service.record_decision("INC-001", DecisionCreate.model_validate(DECISION))
    before = deepcopy((repo.incidents, repo.history))
    response = client.post(
        "/incidents/INC-001/filing", json={**FILING, "filedAt": "2025-09-01T00:00:00Z"}, headers=KEY
    )
    assert response.status_code == 400 and response.json()["error"] == "INVALID_FILED_AT"
    assert "filedAt" in response.json()["message"]
    assert (repo.incidents, repo.history) == before


@pytest.mark.parametrize("endpoint,payload", [("corrections", CORRECTION), ("filing", FILING)])
@pytest.mark.parametrize("case", ["valid", "missing", "malformed", "invalid"])
def test_phase5_parent_precedes_body_validation(
    phase5_http: tuple[TestClient, Repository, Phase5Service],
    endpoint: str,
    payload: dict[str, object],
    case: str,
) -> None:
    """Model 4 and REQ-14: parent lookup precedes body errors without writes."""
    client, repo, _ = phase5_http
    before = deepcopy((repo.incidents, repo.history))
    body = {
        "valid": payload,
        "missing": {},
        "invalid": {**payload, "filedAt" if endpoint == "filing" else "decision": "bad"},
    }
    kwargs = {"content": "{"} if case == "malformed" else {"json": body[case]}
    assert client.post(f"/incidents/missing/{endpoint}", headers=KEY, **kwargs).status_code == 404
    if case != "valid":
        assert (
            client.post(f"/incidents/INC-001/{endpoint}", headers=KEY, **kwargs).status_code == 400
        )
    assert (repo.incidents, repo.history) == before


@pytest.mark.parametrize("endpoint", ["corrections", "filing"])
@pytest.mark.parametrize("key", [None, "wrong"])
def test_phase5_auth_precedes_parent_and_body(
    phase5_http: tuple[TestClient, Repository, Phase5Service], endpoint: str, key: str | None
) -> None:
    """REQ-13/AC-14: authentication precedes parent lookup and body parsing."""
    client, repo, _ = phase5_http
    before = deepcopy((repo.incidents, repo.history))
    headers = {} if key is None else {"X-API-Key": key}
    assert (
        client.post(f"/incidents/missing/{endpoint}", content="{", headers=headers).status_code
        == 401
    )
    assert (repo.incidents, repo.history) == before


@pytest.mark.parametrize("endpoint", ["corrections", "filing"])
def test_phase5_success_and_workflow_conflict(
    phase5_http: tuple[TestClient, Repository, Phase5Service], endpoint: str
) -> None:
    """REQ-06/AC-08, REQ-11/AC-11 and REQ-08/AC-15: writes and conflicts."""
    client, repo, service = phase5_http
    if endpoint == "filing":
        before = deepcopy((repo.incidents, repo.history))
        assert client.post("/incidents/INC-001/filing", json=FILING, headers=KEY).status_code == 409
        assert (repo.incidents, repo.history) == before
    service.record_decision("INC-001", DecisionCreate.model_validate(DECISION))
    payload = CORRECTION if endpoint == "corrections" else FILING
    response = client.post(f"/incidents/INC-001/{endpoint}", json=payload, headers=KEY)
    assert response.status_code == 201
    if endpoint == "filing":
        before = deepcopy((repo.incidents, repo.history))
        assert client.post("/incidents/INC-001/filing", json=FILING, headers=KEY).status_code == 409
        assert (repo.incidents, repo.history) == before
    else:
        service.record_filing("INC-001", FilingCreate.model_validate(FILING))
        before = deepcopy((repo.incidents, repo.history))
        assert (
            client.post("/incidents/INC-001/corrections", json=payload, headers=KEY).status_code
            == 409
        )
        assert (repo.incidents, repo.history) == before
