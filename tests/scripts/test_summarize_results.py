"""Self-tests for scripts/summarize_results (no service; runs in CI).

Owner: Mohit. The summarizer must report pytest's own JUnit totals and the
tester plugin's revision/outcome events without inventing or dropping counts,
and it must distinguish a documented xfail from an ordinary skip.
"""

import json
from pathlib import Path

import pytest

from scripts.summarize_results import build_summary, parse_events, parse_junit

JUNIT = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<testsuites><testsuite name="pytest" errors="1" failures="2" skipped="3" '
    'tests="10" time="1.25"></testsuite></testsuites>'
)


def _events() -> str:
    lines = [
        {
            "event": "run_started",
            "timestamp": "2026-12-13T00:00:00+00:00",
            "target_url": "https://api.example.edu",
            "tester_version": "tester-sha",
            "target_version": "api-sha",
        },
        {"event": "result", "nodeid": "a::t1", "outcome": "passed", "xfail": False},
        {"event": "result", "nodeid": "a::t2", "outcome": "failed", "xfail": False},
        {"event": "result", "nodeid": "a::t3", "outcome": "skipped", "xfail": True},
        {"event": "result", "nodeid": "a::t4", "outcome": "skipped", "xfail": False},
        {"event": "run_finished", "duration_seconds": 2.5, "exitstatus": 1},
    ]
    return "\n".join(json.dumps(line) for line in lines) + "\n"


def test_junit_totals_are_summed_and_passed_is_derived(tmp_path: Path) -> None:
    path = tmp_path / "r.xml"
    path.write_text(JUNIT)
    totals = parse_junit(path)
    assert totals["tests"] == 10
    assert totals["failures"] == 2 and totals["errors"] == 1 and totals["skipped"] == 3
    assert totals["passed"] == 4  # 10 - 2 - 1 - 3
    assert totals["time"] == pytest.approx(1.25)


def test_events_separate_xfail_from_skip_and_record_revision(tmp_path: Path) -> None:
    path = tmp_path / "e.jsonl"
    path.write_text(_events())
    info = parse_events(path)
    assert info["target_version"] == "api-sha"
    assert info["tester_version"] == "tester-sha"
    assert info["wall_clock_seconds"] == 2.5
    assert info["outcomes"] == {"pass": 1, "fail": 1, "error": 0, "skip": 1, "xfail": 1}


def test_summary_without_events_omits_revision(tmp_path: Path) -> None:
    path = tmp_path / "r.xml"
    path.write_text(JUNIT)
    summary = build_summary(parse_junit(path), None)
    assert summary["counts"]["total"] == 10
    assert "tested_revision" not in summary


def test_summary_with_events_reports_tested_revision(tmp_path: Path) -> None:
    xml = tmp_path / "r.xml"
    xml.write_text(JUNIT)
    events = tmp_path / "e.jsonl"
    events.write_text(_events())
    summary = build_summary(parse_junit(xml), parse_events(events))
    assert summary["tested_revision"] == "api-sha"
    assert summary["wall_clock_seconds"] == 2.5
    assert summary["outcome_breakdown"]["xfail"] == 1
