"""Regression coverage for the two documented Phase 5 service defects.

Owner: Mohit (tests). The defects themselves are service/contract issues owned
by Astha and the pod; see docs/phase5/srihari-persistence-handoff.md
("Found while probing") and docs/contract-issues.md. Both were reproduced
black-box against the integrated adapter on 2026-12-12.

Each test asserts the behaviour the pod contract is expected to require, and
is marked xfail(strict=True) with the owner and the open decision it waits on.
Strict xfail keeps the issue visible without a broad skip or an invented
"expected" value: while the defect is present the test is a known xfail; the
moment the fix lands the test turns into a hard failure (XPASS), which forces a
rerun and an honest reclassification. No production behaviour is changed here,
and no expected value is taken from production calendar or service code.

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


@pytest.mark.xfail(
    strict=True,
    reason="Open issue PH5-1 (owner: Astha). DecisionService.deadline_status ignores the "
    "filing, so a FILED incident still reports OVERDUE after its deadline. The pod has not "
    "fixed whether a filed incident reports NOT_APPLICABLE or a filed state. "
    "docs/phase5/srihari-persistence-handoff.md.",
)
def test_ph5_1_filed_on_time_incident_is_not_overdue(api: ApiClient) -> None:
    """A filed ON_TIME incident must not be reported OVERDUE once the deadline passes.

    Expected (contract intent): a FILED incident's deadline status is no longer
    OVERDUE; NOT_APPLICABLE or a filed-specific state is the likely result. The
    exact value is a pod decision, so this only asserts the stable fact that
    OVERDUE is wrong for a timely filed incident.
    """
    incident = _material_and_filed_on_time(api)
    assert get_incident(api, incident)["status"] == "FILED"
    response = api.get(f"/incidents/{incident}/deadline-status", params={"as_of": AFTER_DEADLINE})
    assert response.status_code == 200, response.text
    assert response.json()["status"] != "OVERDUE", response.text


@pytest.mark.xfail(
    strict=True,
    reason="Open issue PH5-2 (owner: Astha / pod). A filing dated before the decision's "
    "determinedAt is accepted as ON_TIME; no filing-time sanity check exists. The pod has "
    "not decided whether a pre-determination filedAt is a 400. "
    "docs/phase5/srihari-persistence-handoff.md.",
)
def test_ph5_2_filing_before_determination_is_rejected(api: ApiClient) -> None:
    """A filing dated before the recorded determination should be a 400.

    The decision is determined 2025-09-29; a filing claiming 2025-09-10 would
    be impossible in reality. Expected: 400 naming filedAt, and no filing
    recorded. The current API accepts it, so this is a known xfail.
    """
    incident, payload = setup_decision(api)
    assert api.post(f"/incidents/{incident}/decisions", json=payload).status_code == 201
    before = get_incident(api, incident)
    response = api.post(
        f"/incidents/{incident}/filing",
        json={"filedAt": "2025-09-10T12:00:00-04:00", "accessionNumber": "synthetic-pre-filing"},
    )
    assert_error_body(response, 400)
    after = get_incident(api, incident)
    assert after["status"] == before["status"]
    assert after.get("filing") in (None, before.get("filing"))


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
