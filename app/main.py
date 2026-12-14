"""FastAPI application entry point.

Owner: Srihari (infrastructure).

Registers shared middleware and error handlers plus health/reset and Phase 3
incident/evidence routers.
"""

import logging
import os
import re
import time
import uuid
from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.auth import API_KEY_HEADER, ApiKeyMiddleware
from app.coverage_runtime import session_coverage
from app.errors import register_error_handlers
from app.routes import decisions, evidence, incidents, phase5, system, test_interface

logger = logging.getLogger("app.requests")

# The git commit this build came from, set at image build time (Dockerfile
# GIT_COMMIT build arg). Sent on every response as X-App-Commit so anyone can
# check which version is deployed (submission Q2, commit mapping).
APP_COMMIT = os.environ.get("GIT_COMMIT", "unknown")

# IDs that appear in paths (INC-001, EVD-001, ...), logged so a request can be
# traced to the record it touched without logging any of the record's content.
_PUBLIC_ID = re.compile(r"\b(?:INC|EVD|DEC|FIL)-\d+\b")


# Sent on every response: JSON must not be sniffed as another type, incident
# data must not be cached by browsers or proxies, and pages can't be framed.
SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"cache-control", b"no-store"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
]
DESTRUCTIVE_PATHS = frozenset({"/reset", "/test/setup"})
audit = logging.getLogger("app.audit")


class RequestLogMiddleware:
    """One log line per request: id, method, path, status, duration, record IDs.

    Never logs headers (they carry the API key) or request/response bodies
    (they carry incident details).
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = uuid.uuid4().hex[:12]
        started = time.perf_counter()
        status = 500

        async def send_with_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = list(message.get("headers", []))
                headers.append((b"x-request-id", request_id.encode()))
                headers.append((b"x-app-commit", APP_COMMIT.encode()))
                headers.extend(SECURITY_HEADERS)
                message["headers"] = headers
            await send(message)

        try:
            if scope["path"].startswith("/test/"):
                # testing-interface requests don't count toward a session's coverage
                with session_coverage.interface_request():
                    await self.app(scope, receive, send_with_status)
            else:
                await self.app(scope, receive, send_with_status)
        finally:
            ids = ",".join(_PUBLIC_ID.findall(scope["path"])) or "-"
            client = scope.get("state", {}).get("client_id") or "-"
            logger.info(
                "request_id=%s method=%s path=%s status=%s duration_ms=%.1f ids=%s client=%s",
                request_id,
                scope["method"],
                scope["path"],
                status,
                (time.perf_counter() - started) * 1000,
                ids,
                client,
            )
            if scope["method"] == "POST" and scope["path"] in DESTRUCTIVE_PATHS:
                # audit trail for operations that delete data: who, what, result
                audit.warning(
                    "destructive operation path=%s client=%s status=%s request_id=%s",
                    scope["path"],
                    client,
                    status,
                    request_id,
                )


def _document_api_key(application: FastAPI) -> None:
    """Declare the X-API-Key header in the OpenAPI document.

    Documentation only: it gives the /docs page an "Authorize" button, so the
    key can be entered once and every "Try it out" request sends it. The
    actual check is ApiKeyMiddleware, which runs whether or not this exists.
    /health is marked as needing no key, as in the contract.
    """

    def openapi() -> dict[str, Any]:
        if application.openapi_schema is None:
            schema = get_openapi(
                title=application.title,
                version=application.version,
                routes=application.routes,
            )
            schema.setdefault("components", {})["securitySchemes"] = {
                "ApiKey": {"type": "apiKey", "in": "header", "name": API_KEY_HEADER}
            }
            schema["security"] = [{"ApiKey": []}]
            for method in schema.get("paths", {}).get("/health", {}).values():
                method["security"] = []
            _document_errors(schema)
            application.openapi_schema = schema
        return application.openapi_schema

    application.openapi = openapi  # type: ignore[method-assign]


def _document_errors(schema: dict[str, Any]) -> None:
    """Describe the error handlers without changing route execution."""
    components = schema["components"].setdefault("schemas", {})
    components["ApiErrorResponse"] = {
        "type": "object",
        "required": ["error", "message"],
        "properties": {"error": {"type": "string"}, "message": {"type": "string"}},
    }
    components["TestingErrorResponse"] = {
        "type": "object",
        "required": ["message", "source"],
        "properties": {
            "message": {"type": "string"},
            "source": {"type": "string", "const": "system"},
            "error": {"type": "string"},
        },
    }
    errors: dict[tuple[str, str], tuple[int, ...]] = {
        ("/health", "get"): (500,),
        ("/reset", "post"): (401, 500),
        ("/incidents", "post"): (400, 401, 500),
        ("/incidents/{incidentId}", "get"): (400, 401, 404, 500, 503),
        ("/incidents/{incidentId}/evidence", "post"): (400, 401, 404, 500, 503),
        ("/incidents/{incidentId}/decisions", "post"): (400, 401, 404, 409, 500, 503),
        ("/incidents/{incidentId}/deadline-status", "get"): (400, 401, 404, 500, 503),
        ("/incidents/{incidentId}/corrections", "post"): (400, 401, 404, 409, 500, 503),
        ("/incidents/{incidentId}/filing", "post"): (400, 401, 404, 409, 500, 503),
        ("/incidents/{incidentId}/timeline", "get"): (400, 401, 404, 500, 503),
        ("/test/setup", "post"): (400, 401, 409, 500),
        ("/test/report", "get"): (400, 401, 404, 500),
    }
    descriptions = {
        400: "Invalid request",
        401: "Missing or invalid API key",
        404: "Resource not found",
        409: "State conflict",
        500: "Internal server error",
        503: "Dependency unavailable",
    }
    for (path, method), statuses in errors.items():
        responses = schema["paths"][path][method]["responses"]
        responses.pop("422", None)
        for code in list(responses):
            if code.isdigit() and int(code) >= 400 and int(code) not in statuses:
                del responses[code]
        for status in statuses:
            reference = "TestingErrorResponse" if path.startswith("/test/") else "ApiErrorResponse"
            body: dict[str, Any] = {"$ref": f"#/components/schemas/{reference}"}
            if path.startswith("/test/") and status == 500:
                body = {"oneOf": [body, {"$ref": "#/components/schemas/ApiErrorResponse"}]}
            responses[str(status)] = {
                "description": descriptions[status],
                "content": {"application/json": {"schema": body}},
            }
    schema["paths"]["/test/setup"]["post"]["requestBody"] = {
        "required": True,
        "content": {
            "application/json": {"schema": test_interface.SetupRequest.model_json_schema()}
        },
    }


def create_app() -> FastAPI:
    application = FastAPI(
        title="Cybersecurity Incident and Evidence Management API",
        version="0.1.0",
    )
    register_error_handlers(application)
    application.include_router(system.router)
    application.include_router(test_interface.router)
    application.include_router(incidents.router)
    application.include_router(evidence.router)
    application.include_router(decisions.router)
    application.include_router(phase5.router)
    # Middleware runs outermost-last-added: logging wraps auth, so rejected
    # requests (401) are logged too.
    application.add_middleware(ApiKeyMiddleware)
    application.add_middleware(RequestLogMiddleware)
    _document_api_key(application)
    return application


# Per-session code coverage for GET /test/report (only when APP_COVERAGE=1).
# Started in app/__init__.py; start() again is a no-op if it is already running.
session_coverage.start()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
app = create_app()
session_coverage.end_startup()
