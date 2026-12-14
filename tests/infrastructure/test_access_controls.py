"""Access controls added in Phase 6 (Q9): per-client keys, audit, headers, size cap.

Owner: Srihari. The pod contract has one X-API-Key; the shared key must keep
working exactly as before. On top of it: optional per-client keys (API_KEYS)
so each client is identified in the logs and can be revoked alone, an audit
line for operations that delete data, security headers on every response, and
a 1 MiB body cap enforced after authentication (401 still comes first).
"""

import json
import logging

import pytest
from fastapi.testclient import TestClient

from app.auth import MAX_BODY_BYTES, identify_client
from tests.infrastructure.conftest import TEST_KEY, _clear_caches

GRADER_KEY = "grader-key-not-real"


@pytest.fixture
def per_client(monkeypatch: pytest.MonkeyPatch, settings_env: None) -> None:
    monkeypatch.setenv("API_KEYS", json.dumps({"grader": GRADER_KEY, "team13": "t13-key-not-real"}))
    _clear_caches()


def test_shared_key_and_per_client_keys_are_identified(per_client: None) -> None:
    assert identify_client(TEST_KEY) == "shared"
    assert identify_client(GRADER_KEY) == "grader"
    assert identify_client("t13-key-not-real") == "team13"
    assert identify_client("wrong") is None
    assert identify_client("") is None


def test_blank_or_malformed_api_keys_never_open_access(
    monkeypatch: pytest.MonkeyPatch, settings_env: None
) -> None:
    monkeypatch.setenv("API_KEYS", json.dumps({"broken": ""}))
    _clear_caches()
    assert identify_client("") is None
    monkeypatch.setenv("API_KEYS", "{not json")
    _clear_caches()
    assert identify_client(TEST_KEY) == "shared"  # shared key unaffected
    assert identify_client("{not json") is None


def test_per_client_key_is_accepted_and_logged_by_id_not_key(
    per_client: None, client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="app.requests")
    response = client.get("/no-such-route", headers={"X-API-Key": GRADER_KEY})
    assert response.status_code == 404  # authenticated, then routed
    line = next(r.getMessage() for r in caplog.records if r.name == "app.requests")
    assert "client=grader" in line and GRADER_KEY not in caplog.text


def test_wrong_key_is_still_401(per_client: None, client: TestClient) -> None:
    response = client.get("/incidents/INC-001", headers={"X-API-Key": "wrong"})
    assert response.status_code == 401 and response.json()["error"] == "UNAUTHORIZED"


def test_security_headers_on_every_response(client: TestClient) -> None:
    for response in (client.get("/health"), client.get("/incidents/INC-001")):  # public and 401
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-frame-options"] == "DENY"


def test_oversized_body_is_413_only_after_authentication(client: TestClient) -> None:
    big = "x" * (MAX_BODY_BYTES + 1)
    unauthenticated = client.post(
        "/incidents", content=big, headers={"Content-Type": "application/json"}
    )
    assert unauthenticated.status_code == 401  # Model 4: authentication first
    authenticated = client.post(
        "/incidents",
        content=big,
        headers={"Content-Type": "application/json", "X-API-Key": TEST_KEY},
    )
    assert authenticated.status_code == 413 and authenticated.json()["error"] == "PAYLOAD_TOO_LARGE"


def test_destructive_operations_are_audited(database: str, client: TestClient) -> None:
    # a handler on the audit logger itself, so the check doesn't depend on
    # propagation to pytest's root capture
    records: list[logging.LogRecord] = []

    class Collect(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    handler = Collect(level=logging.INFO)
    audit_logger = logging.getLogger("app.audit")
    audit_logger.addHandler(handler)
    previous, was_disabled = audit_logger.level, audit_logger.disabled
    audit_logger.setLevel(logging.INFO)
    # the database fixture runs Alembic, whose fileConfig() disables loggers that
    # already exist; in production migrations run in a separate process first
    audit_logger.disabled = False
    try:
        assert client.post("/reset", headers={"X-API-Key": TEST_KEY}).status_code == 200
    finally:
        audit_logger.removeHandler(handler)
        audit_logger.setLevel(previous)
        audit_logger.disabled = was_disabled
    messages = [r.getMessage() for r in records]
    assert any(
        "path=/reset" in m and "client=shared" in m and "status=200" in m for m in messages
    ), messages
