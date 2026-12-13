"""The tester plugin records the tested API revision (owner: Mohit).

A deployed run must state which API revision it tested. app.main stamps every
response with X-App-Commit; the plugin reads it from the target's /health at
the start of a run and writes it into the run_started event. These tests pin
that behaviour, including the honest "unavailable" messages when the revision
cannot be confirmed, so a run never silently claims an unknown revision.
"""

import httpx
import pytest

import tester.pytest_plugin as plugin


def _mock_get(monkeypatch: pytest.MonkeyPatch, handler: object) -> None:
    def fake_get(url: str, timeout: float) -> httpx.Response:
        client = httpx.Client(transport=httpx.MockTransport(handler))  # type: ignore[arg-type]
        return client.get(url)

    monkeypatch.setattr(httpx, "get", fake_get)


def test_reads_revision_from_the_targets_x_app_commit(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/health"
        return httpx.Response(200, headers={"X-App-Commit": "deadbeef"})

    _mock_get(monkeypatch, handler)
    assert plugin._target_revision("https://api.example.edu/") == "deadbeef"


def test_missing_base_url_is_reported_not_guessed() -> None:
    assert plugin._target_revision("unavailable").startswith("unavailable")
    assert plugin._target_revision("").startswith("unavailable")


def test_unreachable_target_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    _mock_get(monkeypatch, handler)
    result = plugin._target_revision("https://api.example.edu")
    assert result.startswith("unavailable") and "ConnectError" in result


def test_missing_header_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200)

    _mock_get(monkeypatch, handler)
    result = plugin._target_revision("https://api.example.edu")
    assert result.startswith("unavailable") and "X-App-Commit" in result
