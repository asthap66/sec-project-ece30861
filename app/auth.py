"""X-API-Key authentication (REQ-13, AC-14).

Owner: Srihari (infrastructure).

Every endpoint except GET /health needs a valid key in the X-API-Key header;
a missing or wrong key gets 401 in the contract's error format.

The check runs as middleware, before routing. That way the key is checked
first for every request, including ones for IDs or methods that don't exist:
without a key you get 401, never a 404/405/400 that reveals something about
the data. This is the precedence the acceptance tests assume
(docs/contract-issues.md #4).

require_api_key() is the same check as a FastAPI dependency, for routes that
want to state it explicitly; with the middleware in place it is a second line
of defence, not a requirement.
"""

import hmac
import json
import logging

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import get_settings
from app.errors import ApiError, error_response

API_KEY_HEADER = "X-API-Key"

# Paths that don't need a key: the health check (contract), plus FastAPI's
# generated docs, which describe the API but expose no data.
PUBLIC_PATHS = frozenset({"/health", "/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"})

logger = logging.getLogger("app.auth")


# Request bodies above this are refused (413) after authentication. The
# contract's largest body (a decision with evidence IDs) is a few KB; Cloud Run
# would otherwise accept up to 32 MiB.
MAX_BODY_BYTES = 1024 * 1024


def _configured_keys() -> list[tuple[str, str]]:
    """(client id, key) pairs: the shared API_KEY plus any API_KEYS entries."""
    settings = get_settings()
    keys = [("shared", settings.api_key.get_secret_value())]
    raw = settings.api_keys.get_secret_value().strip()
    if raw:
        try:
            parsed = json.loads(raw)
        except ValueError:
            logger.error("API_KEYS is not valid JSON; per-client keys ignored")
            parsed = {}
        if isinstance(parsed, dict):
            keys += [(str(client), str(key)) for client, key in parsed.items()]
    return [(client, key) for client, key in keys if key]  # a blank key never means "no auth"


def identify_client(provided: str | None) -> str | None:
    """The client ID whose key matches, or None. Every configured key is
    compared in constant time, so timing doesn't reveal which one matched."""
    if not provided:
        return None
    found = None
    for client, key in _configured_keys():
        if hmac.compare_digest(provided.encode(), key.encode()) and found is None:
            found = client
    return found


def key_is_valid(provided: str | None) -> bool:
    """Constant-time comparison against the configured keys."""
    return identify_client(provided) is not None


def require_api_key(request: Request) -> None:
    """FastAPI dependency: 401 unless X-API-Key matches."""
    if not key_is_valid(request.headers.get(API_KEY_HEADER)):
        raise ApiError(401, "UNAUTHORIZED", "missing or invalid API key")


class ApiKeyMiddleware:
    """Rejects requests without a valid key before they reach any route."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in PUBLIC_PATHS:
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        try:
            client = identify_client(headers.get(API_KEY_HEADER.lower()))
            allowed = client is not None
        except Exception:  # noqa: BLE001 - e.g. API_KEY not configured: fail closed
            logger.error("API key check failed; is API_KEY configured?")
            response = error_response(500, "INTERNAL_ERROR", "server is not configured")
            await response(scope, receive, send)
            return
        if not allowed:
            response = error_response(401, "UNAUTHORIZED", "missing or invalid API key")
            if scope["path"].startswith("/test/"):
                # testing-interface endpoints need {"message", "source"} too
                response = JSONResponse(
                    status_code=401,
                    content={
                        "error": "UNAUTHORIZED",
                        "message": "missing or invalid API key",
                        "source": "system",
                    },
                )
            await response(scope, receive, send)
            return
        # authenticated: record who (by client ID, never the key) for the request log
        scope.setdefault("state", {})["client_id"] = client
        try:
            declared = int(headers.get("content-length", "0") or 0)
        except ValueError:
            declared = 0
        if declared > MAX_BODY_BYTES:
            response = error_response(
                413, "PAYLOAD_TOO_LARGE", f"request body exceeds {MAX_BODY_BYTES} bytes"
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
