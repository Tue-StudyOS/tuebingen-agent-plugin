from __future__ import annotations

from collections.abc import Callable
from html import escape
from typing import Protocol, cast

import anyio
from starlette.requests import Request
from starlette.responses import HTMLResponse, Response
from starlette.routing import BaseRoute, Route
from tue_api_wrapper.client import AlmaClient  # type: ignore[import-untyped]

from tuebingen_plugin.config import Settings
from tuebingen_plugin.connection_intents import ConnectionIntent, ConnectionIntentRegistry
from tuebingen_plugin.errors import PluginError
from tuebingen_plugin.rate_limit import AttemptLimiter
from tuebingen_plugin.sessions import AlmaSessionRegistry

_CSRF_COOKIE = "alma_csrf"
_SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    ),
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


class AlmaConnectionClient(Protocol):
    session: object

    def login(self, username: str, password: str) -> object: ...

    def fetch_account_profile(self) -> object: ...


ClientFactory = Callable[[], AlmaConnectionClient]


def connection_routes(
    settings: Settings,
    *,
    intents: ConnectionIntentRegistry,
    sessions: AlmaSessionRegistry,
    client_factory: ClientFactory | None = None,
    limiter: AttemptLimiter | None = None,
) -> list[BaseRoute]:
    factory = client_factory or cast(ClientFactory, AlmaClient)
    attempt_limiter = limiter or AttemptLimiter(max_attempts=5, window_seconds=5 * 60)

    async def connect_form(request: Request) -> Response:
        return _form_response(request, intents, purpose="connect", heading="Connect Alma")

    async def connect(request: Request) -> Response:
        if not _valid_origin(request, settings):
            return _message("Request rejected.", 403)
        client_key = request.client.host if request.client is not None else "unknown"
        if not attempt_limiter.allow(client_key):
            return _message("Too many connection attempts. Try again later.", 429)
        try:
            form = await request.form()
            state = _form_value(form.get("state"))
            csrf = _form_value(form.get("csrf_token"))
            if request.cookies.get(_CSRF_COOKIE) != csrf:
                raise PluginError(
                    "invalid_request", "The connection request could not be verified."
                )
            intent = intents.consume(state, csrf, purpose="connect")
            username = _form_value(form.get("username"))
            password = _form_value(form.get("password"))
            if not username or not password:
                raise PluginError("invalid_request", "Username and password are required.")
        except PluginError as error:
            return _message(error.message, 400)

        client = factory()
        try:
            await anyio.to_thread.run_sync(_authenticate, client, username, password)
        except Exception:
            _close(client)
            return _message(
                "Alma could not be connected. Check the credentials and try again.", 401
            )
        finally:
            del username, password
        attempt_limiter.clear(client_key)
        try:
            sessions.put(intent.subject, client)
        except PluginError:
            _close(client)
            return _message(
                "Alma authenticated, but the secure session could not be stored. "
                "Try again later.",
                503,
            )
        return _message(
            "Alma connected. You can close this page and return to the agent.", 200
        )

    async def disconnect_form(request: Request) -> Response:
        return _form_response(
            request, intents, purpose="disconnect", heading="Disconnect Alma"
        )

    async def disconnect(request: Request) -> Response:
        if not _valid_origin(request, settings):
            return _message("Request rejected.", 403)
        try:
            form = await request.form()
            state = _form_value(form.get("state"))
            csrf = _form_value(form.get("csrf_token"))
            if request.cookies.get(_CSRF_COOKIE) != csrf:
                raise PluginError(
                    "invalid_request", "The disconnect request could not be verified."
                )
            intent = intents.consume(state, csrf, purpose="disconnect")
        except PluginError as error:
            return _message(error.message, 400)
        sessions.disconnect(intent.subject)
        return _message("Alma disconnected. The encrypted session was removed.", 200)

    return [
        Route("/connect/alma", connect_form, methods=["GET"]),
        Route("/connect/alma", connect, methods=["POST"]),
        Route("/disconnect/alma", disconnect_form, methods=["GET"]),
        Route("/disconnect/alma", disconnect, methods=["POST"]),
    ]


def _form_response(
    request: Request,
    intents: ConnectionIntentRegistry,
    *,
    purpose: str,
    heading: str,
) -> Response:
    try:
        intent = intents.peek(request.query_params.get("state", ""))
        if intent.purpose != purpose:
            raise PluginError("invalid_request", "This connection link is invalid.")
    except PluginError as error:
        return _message(error.message, 400)
    response = HTMLResponse(
        _form_html(intent, purpose=purpose, heading=heading), headers=_SECURITY_HEADERS
    )
    response.set_cookie(
        _CSRF_COOKIE,
        intent.csrf_token,
        secure=True,
        httponly=True,
        samesite="lax",
        max_age=600,
    )
    return response


def _form_html(intent: ConnectionIntent, *, purpose: str, heading: str) -> str:
    credentials = ""
    if purpose == "connect":
        credentials = (
            "<label>University username "
            '<input name="username" autocomplete="username" required></label>'
            "<label>Password "
            '<input name="password" type="password" '
            'autocomplete="current-password" required></label>'
        )
    return (
        "<!doctype html><html><head><meta charset=utf-8>"
        "<title>Alma connection</title></head>"
        f"<body><main><h1>{escape(heading)}</h1>"
        "<p>Credentials go directly to this service and are never sent "
        "through agent chat.</p>"
        '<form method="post"><input type="hidden" name="state" '
        f'value="{escape(intent.state)}">'
        f'<input type="hidden" name="csrf_token" value="{escape(intent.csrf_token)}">'
        f"{credentials}<button type=submit>{escape(heading)}</button>"
        "</form></main></body></html>"
    )


def _authenticate(client: AlmaConnectionClient, username: str, password: str) -> None:
    client.login(username, password)
    client.fetch_account_profile()


def _valid_origin(request: Request, settings: Settings) -> bool:
    return request.headers.get("origin") in settings.origins


def _form_value(value: object) -> str:
    return value if isinstance(value, str) else ""


def _message(message: str, status_code: int) -> HTMLResponse:
    body = f"<!doctype html><html><body><main><p>{escape(message)}</p></main></body></html>"
    return HTMLResponse(body, status_code=status_code, headers=_SECURITY_HEADERS)


def _close(client: AlmaConnectionClient) -> None:
    close = getattr(client.session, "close", None)
    if callable(close):
        close()
