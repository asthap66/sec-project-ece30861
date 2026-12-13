"""Model 4, REQ-13/AC-14 and REQ-14: documented errors match handlers."""

from collections.abc import Iterator
from typing import Any
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.main import create_app
from app.routes.test_interface import SetupRequest


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("API_KEY", "local-test-key")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://localhost/test")
    get_settings.cache_clear()
    app = create_app()
    session = Mock(spec=Session)
    session.get.return_value = None
    app.dependency_overrides[get_db] = lambda: session
    with TestClient(app) as value:
        yield value
    get_settings.cache_clear()


def test_documented_error_envelopes_match_runtime(client: TestClient) -> None:
    document = client.get("/openapi.json").json()
    for path, response in (
        ("/incidents", client.post("/incidents", json={}, headers={"X-API-Key": "local-test-key"})),
        (
            "/test/setup",
            client.post("/test/setup", content="{", headers={"X-API-Key": "local-test-key"}),
        ),
    ):
        assert response.status_code == 400
        reference = document["paths"][path]["post"]["responses"]["400"]["content"][
            "application/json"
        ]["schema"]["$ref"]
        schema = document["components"]["schemas"][reference.rsplit("/", 1)[-1]]
        assert set(schema["required"]) <= set(response.json()) <= set(schema["properties"])
    response = client.post("/test/setup", content="{")
    assert response.status_code == 401
    assert set(response.json()) == {"error", "message", "source"}


def test_openapi_error_codes_and_setup_schema(client: TestClient) -> None:
    document = client.get("/openapi.json").json()
    for path, operations in document["paths"].items():
        for method, operation in operations.items():
            assert "422" not in operation["responses"]
            if path != "/health":
                assert "401" in operation["responses"]
            if "{incidentId}" in path:
                assert "404" in operation["responses"]
            if method == "post" and path.endswith(("/decisions", "/corrections", "/filing")):
                assert {"400", "409"} <= set(operation["responses"])
    body = document["paths"]["/test/setup"]["post"]["requestBody"]
    assert body["required"] is True
    assert body["content"]["application/json"]["schema"] == SetupRequest.model_json_schema()
    assert SetupRequest.model_validate({"session_id": "run-123", "setup": {}}).setup == {}
    assert SetupRequest.model_validate({"session_id": "run-123"}).setup == {}


@pytest.mark.parametrize("include_setup", [True, False], ids=["explicit-empty", "omitted"])
def test_setup_field_presence_and_missing_body(client: TestClient, include_setup: bool) -> None:
    headers = {"X-API-Key": "local-test-key"}
    body: dict[str, Any] = {"session_id": "run-123"}
    if include_setup:
        body["setup"] = {}
    response = client.post("/test/setup", json=body, headers=headers)
    assert response.status_code == 201
    assert response.json() == {"session_id": "run-123"}

    missing = client.post("/test/setup", headers=headers)
    assert missing.status_code == 400
    assert missing.json()["source"] == "system"
    assert missing.json()["message"]


def test_openapi_references_resolve(client: TestClient) -> None:
    document = client.get("/openapi.json").json()

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            if "$ref" in value:
                reference = value["$ref"]
                assert reference.startswith("#/")
                node = document
                for part in reference[2:].split("/"):
                    node = node[part.replace("~1", "/").replace("~0", "~")]
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(document)
