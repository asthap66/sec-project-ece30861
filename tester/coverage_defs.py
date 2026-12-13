"""What component and model coverage count, for the tester's suite report.

Owner: Srihari. Course spec, "Coverage fields" (current version):
- component: "how many pod-defined components its tests covered". Our
  components are the pod's project operations (the Q5.1 interface table in
  docs/intra-pod-spec.md); an operation counts as exercised when the suite sent
  at least one request to it.
- model (Phase 5 on, own system only): "total = the number of design
  requirements your team lists for this milestone; covered = the number of
  those requirements your suite evaluated". The list and its test mapping are
  docs/models/design-requirements.md; DESIGN_REQUIREMENTS below must match it
  (tests/tester/test_coverage_defs.py checks that).
"""

import re

# ------------------------------------------------------------- components

# The pod's project operations (Q5.1). /test/* is the course interface, not a
# project component.
COMPONENTS: list[tuple[str, str]] = [
    ("GET", "/health"),
    ("POST", "/incidents"),
    ("GET", "/incidents/{incidentId}"),
    ("POST", "/incidents/{incidentId}/evidence"),
    ("POST", "/incidents/{incidentId}/decisions"),
    ("GET", "/incidents/{incidentId}/deadline-status"),
    ("POST", "/incidents/{incidentId}/corrections"),
    ("POST", "/incidents/{incidentId}/filing"),
    ("GET", "/incidents/{incidentId}/timeline"),
    ("POST", "/reset"),
]


def _pattern(template: str) -> re.Pattern[str]:
    return re.compile("^" + re.sub(r"\\\{[^}]+\\\}", "[^/]+", re.escape(template)) + "/?$")


_COMPONENT_PATTERNS = [(method, template, _pattern(template)) for method, template in COMPONENTS]


def component_of(method: str, path: str) -> str | None:
    """'POST /incidents/INC-001/filing' -> 'POST /incidents/{incidentId}/filing'."""
    path = path.split("?", 1)[0]
    for m, template, pattern in _COMPONENT_PATTERNS:
        if m == method.upper() and pattern.match(path):
            return f"{m} {template}"
    return None


# ---------------------------------------------------- design requirements

DESIGN_VERSION = "design-requirements v1 (2026-12-13), docs/models/design-requirements.md"
DESIGN_DOC = (
    "https://github.com/asthap66/sec-project-ece30861/blob/integration/"
    "docs/models/design-requirements.md"
)

# id -> acceptance test functions that evaluate it (names without parameters).
# An empty tuple: the requirement is listed but no acceptance test evaluates it.
DESIGN_REQUIREMENTS: dict[str, tuple[str, ...]] = {
    "DR-01": ("test_stored_incident_cannot_be_edited_or_deleted",),
    "DR-02": (
        "test_ac04_evidence_is_not_shared_between_incidents",
        "test_ac06_invalid_references_and_future",
        "test_ac08_foreign_evidence_cannot_support_correction",
    ),
    "DR-03": (
        "test_ac08_correction_retains_original_decision",
        "test_ac15_second_ordinary_decision_preserves_original",
    ),
    "DR-04": ("test_ac08_stale_correction_reference_is_rejected",),
    "DR-05": (
        "test_ac06_invalid_decision_no_observable_write",
        "test_ac08_invalid_correction_preserves_state",
        "test_ac08_missing_correction_field_preserves_state",
        "test_invalid_evidence_is_rejected_and_not_attached",
    ),
    "DR-06": (
        "test_ac15_material_decision_after_not_material",
        "test_ac15_filing_requires_material_decision",
        "test_ac15_correction_after_filing_is_conflict",
    ),
    "DR-07": ("test_ac15_duplicate_filing_is_conflict",),
    "DR-08": (
        "test_ac11_filing_boundary_and_stored_detail",
        "test_ph5_1_filed_on_time_incident_is_not_overdue",
        "test_ph5_regression_filed_late_still_reports_stored_result",
    ),
    "DR-09": ("test_ph5_2_filing_before_determination_is_rejected",),
    "DR-10": (
        "test_ac09_material_decision_calendar",
        "test_ac11_eastern_due_date_boundary",
        "test_ac11_model3_business_days",
        "test_ac11_deadline_status_without_filing",
    ),
    "DR-11": ("test_ac06_not_material_has_no_applicable_deadline",),
    "DR-12": (
        "test_ac12_timeline_complete_ordered_and_recording_timestamps",
        "test_ac12_empty_timeline_and_unknown_incident",
        "test_ac13_evidence_summary",
    ),
    "DR-13": (
        "test_ac03_unknown_id_get_and_post_return_404",
        "test_ac08_unknown_incident_correction_is_404",
        "test_ac11_unknown_incident_filing_is_404",
    ),
    "DR-14": (
        "test_ac14_phase4_authentication",
        "test_ac14_phase5_routes_require_key",
        "test_authenticated_route_rejects_bad_key",
        "test_401_uses_error_format",
        "test_health_is_public",
    ),
    "DR-15": (
        "test_ac16_reset_removes_decided_incident",
        "test_reset_succeeds_and_is_repeatable",
        "test_reset_requires_key",
    ),
    "DR-16": ("test_deployment_uses_https",),
    "DR-17": (),  # persistence across restarts: scripts/check_persistence.py, not this suite
    "DR-18": (),  # invalid holiday list stops the app: unit tests only
}


def function_name(nodeid: str) -> str:
    """tests/acceptance/x.py::test_name[param] -> test_name."""
    return nodeid.split("::")[-1].split("[", 1)[0]
