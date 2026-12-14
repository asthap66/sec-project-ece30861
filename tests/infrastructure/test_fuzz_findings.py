"""Regression and property-based tests for robustness findings from fuzzing.

Owner: Srihari. On 2026-12-13 Schemathesis (OpenAPI-driven fuzzing, 536
generated requests) found that a NUL character returned 500 instead of a
client error: in an incident ID (decisions, deadline-status) and, probed
directly, in body text (incident title, evidence summary). PostgreSQL text
can't hold NUL and the driver raised a DataError. These tests pin the fix
(404 for an ID that can't exist, 400 for body text, nothing stored) and keep
fuzzing the input surface with Hypothesis on every run.
"""

import pytest
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from sqlalchemy import func, select

from app import db as db_module
from app.models import Evidence, Incident
from tests.infrastructure.test_decision_database import MATERIAL, incident_with_evidence
from tests.infrastructure.test_feature_routes import KEY

INCIDENT = {
    "title": "Synthetic incident",
    "description": "Synthetic description",
    "discoveredAt": "2025-09-22T12:00:00-04:00",
    "reporterName": "Synthetic reporter",
}


def _count(model: type) -> int:
    with db_module.get_session_factory()() as session:
        return session.scalar(select(func.count()).select_from(model)) or 0


@pytest.mark.parametrize("field", ["title", "description", "reporterName"])
def test_nul_in_incident_text_is_400_and_not_stored(
    database: str, client: TestClient, field: str
) -> None:
    response = client.post("/incidents", json={**INCIDENT, field: "a\x00b"}, headers=KEY)
    assert response.status_code == 400, response.text
    assert response.json()["error"] == "INVALID_BODY"
    assert _count(Incident) == 0


def test_nul_in_evidence_text_is_400_and_not_stored(database: str, client: TestClient) -> None:
    incident = client.post("/incidents", json=INCIDENT, headers=KEY).json()["incidentId"]
    evidence = {
        "category": "TECHNICAL",
        "summary": "x\x00",
        "source": "s",
        "collectedAt": "2025-09-22T12:00:00-04:00",
    }
    response = client.post(f"/incidents/{incident}/evidence", json=evidence, headers=KEY)
    assert response.status_code == 400, response.text
    assert _count(Evidence) == 0


@pytest.mark.parametrize(
    ("method", "suffix"),
    [("GET", ""), ("GET", "/deadline-status"), ("GET", "/timeline"), ("POST", "/decisions")],
)
def test_nul_inside_an_incident_id_is_404_not_500(
    database: str, client: TestClient, method: str, suffix: str
) -> None:
    # the Schemathesis case: a NUL after other characters in the path parameter
    path = "/incidents/%C2%90%2C%00" + suffix
    response = client.request(
        method, path, json=MATERIAL if method == "POST" else None, headers=KEY
    )
    assert response.status_code in (400, 404), response.text  # never 500
    assert response.status_code != 500


@settings(
    max_examples=150,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow],
)
@given(field=st.sampled_from(["title", "description", "reporterName"]), value=st.text(max_size=300))
def test_any_text_in_incident_fields_is_201_or_400_never_500(
    database: str, client: TestClient, field: str, value: str
) -> None:
    response = client.post("/incidents", json={**INCIDENT, field: value}, headers=KEY)
    assert response.status_code in (201, 400), (field, value, response.text)


@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow],
)
@given(
    incident_id=st.text(min_size=1, max_size=40).filter(
        lambda s: "/" not in s and s not in (".", "..")
    ),
    suffix=st.sampled_from(["", "/deadline-status", "/timeline"]),
)
def test_any_incident_id_is_handled_never_500(
    database: str, client: TestClient, incident_id: str, suffix: str
) -> None:
    from urllib.parse import quote

    response = client.get("/incidents/" + quote(incident_id, safe="") + suffix, headers=KEY)
    assert response.status_code in (400, 404), (incident_id, response.text)


def test_existing_incident_still_works_after_fuzzing_paths(
    database: str, client: TestClient
) -> None:
    incident = incident_with_evidence(client)
    assert client.get(f"/incidents/{incident}", headers=KEY).status_code == 200
