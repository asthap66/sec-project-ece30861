"""Summarize a test run's JUnit XML (and optional tester JSONL) into evidence.

Owner: Mohit. Turns the raw artifacts a run already produces into the counts,
duration, and tested revision the Gradescope answers need (Q4.5, Q6.1), so the
numbers are read off the artifacts instead of transcribed by hand.

It computes nothing about the system under test: it only reads the JUnit
totals pytest wrote and the run_started/run_finished events the tester plugin
wrote. If the JSONL is present it adds the target URL, the tester and target
revisions (the latter from the target's X-App-Commit header), the wall-clock
run duration, and an outcome breakdown that distinguishes xpass/xfail.

Usage:
  uv run python -m scripts.summarize_results RESULTS.xml [--events EVENTS.jsonl]
                                                        [--json-out SUMMARY.json]

Exit code 0 on a clean parse, 2 if an input is missing or malformed. It does
not fail on test failures; it reports them. Record real runs in docs/test-results/.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

_OUTCOME_KEYS = ("pass", "fail", "error", "skip", "xfail")


def fail(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(2)


def parse_junit(path: Path) -> dict[str, Any]:
    """Read pytest's own totals from the JUnit XML, summed over all suites."""
    try:
        root = ElementTree.parse(path).getroot()  # noqa: S314 - our own CI artifact
    except (OSError, ElementTree.ParseError) as exc:
        fail(f"could not read JUnit XML {path}: {exc}")
    suites = root.iter("testsuite")
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0, "time": 0.0}
    for suite in suites:
        totals["tests"] += int(suite.get("tests", "0"))
        totals["failures"] += int(suite.get("failures", "0"))
        totals["errors"] += int(suite.get("errors", "0"))
        totals["skipped"] += int(suite.get("skipped", "0"))
        totals["time"] += float(suite.get("time", "0") or 0.0)
    totals["passed"] = totals["tests"] - totals["failures"] - totals["errors"] - totals["skipped"]
    return totals


def parse_events(path: Path) -> dict[str, Any]:
    """Read the tester plugin's run_started/run_finished and per-test outcomes."""
    info: dict[str, Any] = {"outcomes": dict.fromkeys(_OUTCOME_KEYS, 0)}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        fail(f"could not read events JSONL {path}: {exc}")
    for line in lines:
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError as exc:
            fail(f"malformed JSONL line in {path}: {exc}")
        kind = event.get("event")
        if kind == "run_started":
            info["target_url"] = event.get("target_url")
            info["tester_version"] = event.get("tester_version")
            info["target_version"] = event.get("target_version")
            info["started"] = event.get("timestamp")
        elif kind == "run_finished":
            info["wall_clock_seconds"] = event.get("duration_seconds")
            info["exitstatus"] = event.get("exitstatus")
        elif kind == "result":
            # The JSONL uses pytest raw outcomes; map to course outcome names.
            # A skip tagged xfail is a documented known-defect, counted separately.
            outcome = event.get("outcome")
            if event.get("xfail") and outcome == "skipped":
                info["outcomes"]["xfail"] += 1
                continue
            bucket = {
                "passed": "pass",
                "failed": "fail",
                "setup_error": "error",
                "skipped": "skip",
            }.get(outcome or "")
            if bucket:
                info["outcomes"][bucket] += 1
    return info


def build_summary(junit: dict[str, Any], events: dict[str, Any] | None) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "counts": {
            "total": junit["tests"],
            "passed": junit["passed"],
            "failed": junit["failures"],
            "errors": junit["errors"],
            "skipped": junit["skipped"],
        },
        "junit_time_seconds": round(junit["time"], 3),
    }
    if events is not None:
        summary["target_url"] = events.get("target_url", "unavailable")
        summary["tested_revision"] = events.get("target_version", "unavailable")
        summary["tester_revision"] = events.get("tester_version", "unavailable")
        summary["started"] = events.get("started")
        wall = events.get("wall_clock_seconds")
        summary["wall_clock_seconds"] = round(wall, 3) if isinstance(wall, (int, float)) else None
        summary["outcome_breakdown"] = events["outcomes"]
    return summary


def render(summary: dict[str, Any]) -> str:
    counts = summary["counts"]
    lines = [
        "Test run summary",
        "================",
        f"tested revision : {summary.get('tested_revision', 'unavailable (no JSONL)')}",
        f"target URL      : {summary.get('target_url', 'unavailable (no JSONL)')}",
        f"tester revision : {summary.get('tester_revision', 'unavailable (no JSONL)')}",
        f"started (UTC)   : {summary.get('started', 'unavailable (no JSONL)')}",
        "",
        f"total  : {counts['total']}",
        f"passed : {counts['passed']}",
        f"failed : {counts['failed']}",
        f"errors : {counts['errors']}",
        f"skipped: {counts['skipped']}",
        f"junit time (s): {summary['junit_time_seconds']}",
    ]
    if "wall_clock_seconds" in summary:
        lines.append(f"wall-clock (s): {summary['wall_clock_seconds']}")
    if "outcome_breakdown" in summary:
        breakdown = ", ".join(f"{k}={v}" for k, v in summary["outcome_breakdown"].items())
        lines.append(f"outcome breakdown (JSONL): {breakdown}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("junit", type=Path, help="pytest --junitxml output")
    parser.add_argument("--events", type=Path, help="tester plugin JSONL (TESTER_RESULTS_FILE)")
    parser.add_argument("--json-out", type=Path, help="also write the summary as JSON")
    args = parser.parse_args(argv)

    junit = parse_junit(args.junit)
    events = parse_events(args.events) if args.events else None
    summary = build_summary(junit, events)
    print(render(summary))
    if args.json_out:
        args.json_out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
