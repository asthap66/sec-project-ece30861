"""Component and model coverage definitions (tester/coverage_defs.py) stay true.

The Phase 5 autograder gave 0/5 for model coverage because the tester never
reported coverage.model, and component coverage was always null. These tests
keep the definitions consistent with the docs and the acceptance suite.
"""

import re
from pathlib import Path

from tester.coverage_defs import COMPONENTS, DESIGN_REQUIREMENTS, component_of, function_name
from tester.report import build_report

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "models" / "design-requirements.md"
ACCEPTANCE = ROOT / "tests" / "acceptance"


def _acceptance_test_names() -> set[str]:
    names: set[str] = set()
    for path in ACCEPTANCE.glob("test_*.py"):
        names.update(re.findall(r"^def (test_\w+)", path.read_text(encoding="utf-8"), re.M))
    return names


def test_every_mapped_test_exists_in_the_acceptance_suite() -> None:
    names = _acceptance_test_names()
    missing = {t for tests in DESIGN_REQUIREMENTS.values() for t in tests if t not in names}
    assert not missing, f"mapped tests no longer in tests/acceptance: {sorted(missing)}"


def test_doc_table_matches_the_code() -> None:
    rows = re.findall(r"^\| (DR-\d\d) \|.*\| ([^|]*) \|$", DOC.read_text(encoding="utf-8"), re.M)
    assert [r[0] for r in rows] == list(DESIGN_REQUIREMENTS), "doc IDs and code IDs differ"
    for requirement, tests_cell in rows:
        assert set(re.findall(r"`(test_\w+)`", tests_cell)) >= set(
            DESIGN_REQUIREMENTS[requirement]
        ), f"{requirement}: the doc lists different tests than tester/coverage_defs.py"


def test_components_match_the_pod_interface() -> None:
    assert len(COMPONENTS) == 10
    assert (
        component_of("POST", "/incidents/INC-007/filing") == "POST /incidents/{incidentId}/filing"
    )
    assert component_of("GET", "/incidents/INC-007/deadline-status?as_of=x") == (
        "GET /incidents/{incidentId}/deadline-status"
    )
    assert component_of("POST", "/test/setup") is None  # course interface, not a component
    assert component_of("DELETE", "/incidents/INC-001") is None  # not a pod operation
    assert function_name(
        "tests/acceptance/x.py::test_ac09_material_decision_calendar[thanksgiving]"
    ) == ("test_ac09_material_decision_calendar")


def test_model_coverage_only_for_our_own_system_and_counts_evaluated_requirements() -> None:
    f = "tests/acceptance/test_x.py::"
    planned = [
        f + "test_stored_incident_cannot_be_edited_or_deleted[PUT]",
        f + "test_ac15_duplicate_filing_is_conflict",
        f + "test_deployment_uses_https",
    ]
    records = {
        planned[0]: {"nodeid": planned[0], "outcome": "passed"},
        planned[1]: {"nodeid": planned[1], "outcome": "failed", "message": "assert 201 == 409"},
        planned[2]: {"nodeid": planned[2], "outcome": "skipped", "message": "local target"},
    }
    code = {"covered": 1, "total": 2, "basis": "lines"}
    own = build_report("s", "https://ours", planned, records, code, include_model=True)
    model = own["coverage"]["model"]
    # DR-01 (passed) and DR-07 (failed) were evaluated; DR-16's only test was skipped
    assert (model["covered"], model["total"]) == (2, len(DESIGN_REQUIREMENTS))
    assert "DR-01" in model["basis"] and "DR-07" in model["basis"] and "DR-16" not in model["basis"]
    assert "design-requirements.md" in model["basis"]
    theirs = build_report("s", "https://theirs", planned, records, code, include_model=False)
    assert "model" not in theirs["coverage"]
