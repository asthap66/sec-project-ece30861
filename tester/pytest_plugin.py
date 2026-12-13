"""pytest plugin the tester loads into each suite run (-p tester.pytest_plugin).

Writes one JSON line per event to the file in $TESTER_RESULTS_FILE as the run
goes, so if the run is cut short the results recorded so far survive (course
spec: "Keeps available results if the tester aborts").

Lines:
  {"event": "planned", "tests": [nodeid, ...]}       once, after collection
  {"event": "result", "nodeid", "outcome", "message", "exception"}   per test
"""

import json
import os
import time
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

_FILE = os.environ.get("TESTER_RESULTS_FILE", "")
_seen: dict[str, str] = {}


def _write(record: dict[str, Any]) -> None:
    if _FILE:
        with open(_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")


def _exception_name(report: pytest.TestReport) -> str:
    excinfo = getattr(report, "longrepr", None)
    crash = getattr(getattr(excinfo, "reprcrash", None), "message", "") or ""
    # reprcrash.message looks like "httpx.ReadTimeout: ..." or "AssertionError: ..."
    return crash.split(":", 1)[0].strip() if ":" in crash else ""


def _message(report: pytest.TestReport) -> str:
    crash = getattr(getattr(report, "longrepr", None), "reprcrash", None)
    text = getattr(crash, "message", "") or str(report.longrepr or "")
    return " ".join(text.split())[:500]


@pytest.hookimpl
def pytest_collection_finish(session: pytest.Session) -> None:
    _write({"event": "planned", "tests": [item.nodeid for item in session.items]})


@pytest.hookimpl
def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    nodeid = report.nodeid
    if nodeid in _seen:
        return  # already recorded (e.g. setup failed, then teardown also reports)
    if report.when == "setup" and report.failed:
        outcome = "setup_error"
    elif report.when == "setup" and report.skipped:
        outcome = "skipped"
    elif report.when == "call":
        outcome = "passed" if report.passed else "skipped" if report.skipped else "failed"
    else:
        return
    _seen[nodeid] = outcome
    message = "" if outcome == "passed" else _message(report)
    if outcome == "skipped" and isinstance(report.longrepr, tuple):
        message = str(report.longrepr[2])  # the skip reason
    # A strict xfail that still fails is reported as "skipped" with wasxfail set.
    # Tag it so the evidence can tell a documented known-defect xfail apart from
    # an ordinary "not executed" skip. The course report still counts it as skip.
    was_xfail = bool(getattr(report, "wasxfail", False))
    _write(
        {
            "event": "result",
            "nodeid": nodeid,
            "outcome": outcome,
            "message": message,
            "exception": _exception_name(report),
            "duration_seconds": report.duration,
            "xfail": was_xfail,
        }
    )


_started = 0.0


def _target_revision(base_url: str) -> str:
    """The tested API's revision, read live from its X-App-Commit header.

    The deployed service stamps every response with X-App-Commit (app.main).
    Reading it from /health (public, no key) at the start of a run records the
    exact revision that was tested, instead of leaving it for someone to note
    by hand. Any failure to reach the target is reported, not hidden, so a run
    whose revision could not be confirmed is visible in the evidence.
    """
    if not base_url or base_url == "unavailable":
        return "unavailable: BASE_URL not set"
    try:
        response = httpx.get(f"{base_url.rstrip('/')}/health", timeout=10.0)
    except httpx.HTTPError as exc:
        return f"unavailable: /health unreachable ({type(exc).__name__})"
    revision = response.headers.get("X-App-Commit")
    if not revision:
        return "unavailable: target sent no X-App-Commit header"
    return str(revision)


@pytest.hookimpl
def pytest_sessionstart(session: pytest.Session) -> None:
    global _started
    _started = time.monotonic()
    base_url = os.environ.get("BASE_URL", "unavailable")
    _write(
        {
            "event": "run_started",
            "timestamp": datetime.now(UTC).isoformat(),
            "timezone": "UTC",
            "target_url": base_url,
            "tester_version": os.environ.get("GIT_COMMIT", "unavailable"),
            "target_version": _target_revision(base_url),
        }
    )


@pytest.hookimpl
def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    _write(
        {
            "event": "run_finished",
            "duration_seconds": time.monotonic() - _started,
            "exitstatus": exitstatus,
        }
    )
