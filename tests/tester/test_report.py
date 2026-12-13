"""Report building: outcomes, sources, coverage, aborts (course spec, Tester section)."""

from typing import Any

from tester.report import AC_TOTAL, acceptance_criterion, build_report, classify

F = "tests/acceptance/test_ac01_05_incidents_evidence.py::"
S = "tests/acceptance/test_ac14_security.py::"
CODE = {"covered": 60, "total": 522, "basis": "lines"}


def record(nodeid: str, outcome: str, message: str = "", exception: str = "") -> dict[str, Any]:
    return {"nodeid": nodeid, "outcome": outcome, "message": message, "exception": exception}


def test_acceptance_criteria_mapping() -> None:
    assert acceptance_criterion(F + "test_ac01_create_then_retrieve[x]") == "AC-01"
    assert acceptance_criterion(F + "test_ac05_evidence_is_stored[y]") == "AC-05"
    assert (
        acceptance_criterion(F + "test_stored_incident_cannot_be_edited_or_deleted[PUT]") == "AC-08"
    )
    assert acceptance_criterion(S + "test_health_is_public") == "AC-14"
    assert acceptance_criterion("x.py::test_reset_succeeds_and_is_repeatable") == "AC-16"
    assert acceptance_criterion("x.py::test_something_else") is None


def test_outcomes_follow_the_spec() -> None:
    assert classify(record(F + "test_a", "passed"))["outcome"] == "pass"
    assert classify(record(F + "test_a", "skipped", "no key"))["outcome"] == "skip"
    failed = classify(record(F + "test_a", "failed", "assert 400 == 201", "AssertionError"))
    assert failed["outcome"] == "fail" and "source" not in failed


def test_no_response_is_a_communication_error() -> None:
    result = classify(record(F + "test_a", "failed", "timed out", "httpx.ReadTimeout"))
    assert result["outcome"] == "error" and result["source"] == "communication"


def test_target_5xx_is_a_system_error() -> None:
    result = classify(record(F + "test_a", "failed", "assert 500 == 201", "AssertionError"))
    assert result["outcome"] == "error" and result["source"] == "system"


def test_fixture_failure_is_a_tester_error() -> None:
    result = classify(record(F + "test_a", "setup_error", "fixture broke", "RuntimeError"))
    assert result["outcome"] == "error" and result["source"] == "tester"


def test_every_planned_test_appears_once_with_a_message() -> None:
    planned = [F + "test_ac01_a[1]", F + "test_ac01_a[2]", S + "test_health_is_public"]
    records = {p: record(p, "passed") for p in planned}
    report = build_report("run-1", "https://t", planned, records, CODE)
    ids = [r["test_id"] for r in report["results"]]
    assert len(ids) == len(set(ids)) == 3
    assert all(r["message"] for r in report["results"])
    assert report["session_id"] == "run-1" and report["target_url"] == "https://t"


def test_abort_marks_running_test_error_and_rest_skip() -> None:
    planned = [F + "test_ac01_a", F + "test_ac02_b", F + "test_ac03_c"]
    records = {planned[0]: record(planned[0], "passed")}
    report = build_report("run-1", "https://t", planned, records, CODE, aborted="timeout")
    outcomes = [(r["outcome"], r.get("source")) for r in report["results"]]
    assert outcomes == [("pass", None), ("error", "tester"), ("skip", None)]


def test_coverage_fields() -> None:
    planned = [F + "test_ac01_a", F + "test_ac03_b", S + "test_health_is_public", F + "test_ac04_c"]
    records = {p: record(p, "passed") for p in planned[:3]}
    records[planned[3]] = record(planned[3], "skipped", "no key")
    requests = [
        "GET /health",
        "POST /incidents",
        "GET /incidents/INC-001",
        "GET /incidents/INC-002",
    ]
    coverage = build_report("r", "https://t", planned, records, CODE, requests=requests)["coverage"]
    assert coverage["code"] == CODE
    # components are the pod's project operations; three distinct ones were called
    component = coverage["component"]
    assert (component["covered"], component["total"]) == (3, 10) and component["basis"]
    system = coverage["system"]
    assert (system["covered"], system["total"]) == (3, AC_TOTAL)  # skipped AC-04 not counted
    assert "AC-01" in system["basis"] and "AC-04" not in system["basis"]
    # model coverage only for our own system (course spec, Phase 5 on)
    assert "model" not in coverage


def test_phase4_summary_does_not_claim_full_verification() -> None:
    node = "tests/acceptance/test_phase4_decisions.py::test_ac11_deadline_status_without_filing"
    report = build_report(
        "phase4", "http://localhost", [node], {node: record(node, "failed")}, CODE
    )
    assert report["summary"] == {"pass": 0, "fail": 1, "error": 0, "skip": 0}
    assert "not full verification" in report["coverage"]["system"]["basis"]


def test_calendar_parameter_mapping_distinguishes_ac09_and_ac10() -> None:
    prefix = "test_phase4_decisions.py::test_ac09_material_decision_calendar"
    for case in ("october-holiday", "thanksgiving", "year-boundary", "weekend"):
        assert acceptance_criterion(f"{prefix}[{case}]") == "AC-10"
    for case in ("standard", "utc-midnight", "equivalent-offset"):
        assert acceptance_criterion(f"{prefix}[{case}]") == "AC-09"
