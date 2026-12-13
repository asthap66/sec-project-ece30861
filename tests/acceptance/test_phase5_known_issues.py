"""Regression coverage for the two documented Phase 5 service defects.

Owner: Mohit (tests). The defects themselves are service/contract issues owned
by Astha and the pod; see docs/phase5/srihari-persistence-handoff.md
("Found while probing") and docs/contract-issues.md. Both were reproduced
black-box against the integrated adapter on 2026-12-12.

The Phase 6 pod-approved clarifications are tested using independent inputs.

These tests do not import app schemas, services, or calendar code. Expected
instants and the deadline come from the shared contract and the independent
phase5 scenario fixture.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from tests.acceptance.assertions import assert_error_body
from tests.acceptance.client import ApiClient
from tests.acceptance.test_ac01_05_incidents_evidence import get_incident
from tests.acceptance.test_phase4_decisions import setup_decision

pytestmark = [
    pytest.mark.acceptance,
    pytest.mark.phase5,
    pytest.mark.usefixtures("require_api_key"),
]
SCENARIOS = json.loads(
    (Path(__file__).parents[1] / "fixtures/data/phase5_scenarios.json").read_text()
)
# The original decision in setup_decision() is determined 2025-09-29, so its
# deadline is 2025-10-03 (the fixture oracle), and these instants are safely
# after it. Independent of any production calendar call.
DEADLINE = SCENARIOS["incident"]["deadline"]
AFTER_DEADLINE = "2025-12-01T12:00:00Z"


def _material_and_filed_on_time(api: ApiClient) -> str:
    """Create an incident, decide MATERIAL, and file it ON_TIME before the deadline."""
    incident, payload = setup_decision(api)
    decision = api.post(f"/incidents/{incident}/decisions", json=payload)
    assert decision.status_code == 201, decision.text
    assert decision.json()["deadline"] == DEADLINE, decision.text
    filing = api.post(
        f"/incidents/{incident}/filing",
        json={"filedAt": "2025-10-02T12:00:00-04:00", "accessionNumber": "synthetic-known-issue"},
    )
    assert filing.status_code == 201, filing.text
    body = filing.json()
    assert body["status"] == "FILED" and body["timeliness"] == "ON_TIME", filing.text
    return incident


def test_ph5_1_filed_on_time_incident_is_not_overdue(api: ApiClient) -> None:
    """A currently filed incident has no outstanding filing deadline."""
    incident = _material_and_filed_on_time(api)
    assert get_incident(api, incident)["status"] == "FILED"
    response = api.get(f"/incidents/{incident}/deadline-status", params={"as_of": AFTER_DEADLINE})
    assert response.status_code == 200, response.text
    assert response.json() == {"status": "NOT_APPLICABLE", "deadline": None, "businessDays": 0}


def test_ph5_2_filing_before_determination_is_rejected(api: ApiClient) -> None:
    """Reject an earlier filing without changing the incident or timeline."""
    incident, payload = setup_decision(api)
    assert api.post(f"/incidents/{incident}/decisions", json=payload).status_code == 201
    before = get_incident(api, incident)
    timeline = api.get(f"/incidents/{incident}/timeline")
    assert timeline.status_code == 200
    response = api.post(
        f"/incidents/{incident}/filing",
        json={"filedAt": "2025-09-10T12:00:00-04:00", "accessionNumber": "synthetic-pre-filing"},
    )
    assert_error_body(response, 400)
    assert "filedAt" in response.json()["message"]
    after = get_incident(api, incident)
    assert after == before
    assert api.get(f"/incidents/{incident}/timeline").json() == timeline.json()


def _business_days_label(body: dict[str, Any]) -> int:
    value = body["businessDays"]
    assert isinstance(value, int)
    return value


def test_ph5_regression_filed_late_still_reports_stored_result(api: ApiClient) -> None:
    """Independent guard tied to the two issues above: a LATE filing records its
    stored timeliness, and the stored filing detail keeps that result.

    This is not an xfail. It pins behaviour both issues could disturb: the
    recorded filing timeliness and late-day count must survive and stay
    readable from incident detail, regardless of how deadline-status is later
    corrected. Expected values come from the independent fixture, not from any
    production calendar call.
    """
    late_case = next(c for c in SCENARIOS["filingCases"] if c["name"] == "after-business-day")
    incident, payload = setup_decision(api)
    assert api.post(f"/incidents/{incident}/decisions", json=payload).status_code == 201
    filing = api.post(
        f"/incidents/{incident}/filing",
        json={"filedAt": late_case["filedAt"], "accessionNumber": "synthetic-late-guard"},
    )
    assert filing.status_code == 201, filing.text
    made = filing.json()
    assert made["timeliness"] == late_case["timeliness"] == "LATE"
    assert made["businessDaysLate"] == late_case["businessDaysLate"]
    detail = get_incident(api, incident)
    assert detail["status"] == "FILED"
    assert detail["filing"]["timeliness"] == "LATE"
    assert detail["filing"]["businessDaysLate"] == late_case["businessDaysLate"]
