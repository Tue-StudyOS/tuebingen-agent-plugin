from __future__ import annotations

from html import escape
from typing import cast
from urllib.parse import urlparse

from starlette.requests import Request
from starlette.responses import HTMLResponse, Response
from starlette.routing import BaseRoute, Route
from tue_api_wrapper.client import AlmaClient  # type: ignore[import-untyped]

from tuebingen_plugin.alma_login import ClientFactory, authenticate_alma, close_alma
from tuebingen_plugin.config import Settings
from tuebingen_plugin.connection_intents import ConnectionIntent, ConnectionIntentRegistry
from tuebingen_plugin.errors import PluginError
from tuebingen_plugin.rate_limit import AttemptLimiter
from tuebingen_plugin.sessions import AlmaSessionRegistry

_CSRF_COOKIE = "alma_csrf"
_WIDGET_CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
}
_SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    ),
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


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
        widget = False
        try:
            form = await request.form()
            widget = _form_value(form.get("channel")) == "widget"
        except Exception:
            return _message("Request rejected.", 400)
        if not _valid_request_origin(request, settings, widget=widget):
            return _message("Request rejected.", 403, cors=widget)
        client_key = request.client.host if request.client is not None else "unknown"
        if not attempt_limiter.allow(client_key):
            return _message(
                "Too many connection attempts. Try again later.", 429, cors=widget
            )
        try:
            state = _form_value(form.get("state"))
            csrf = _form_value(form.get("csrf_token"))
            cookie_csrf = request.cookies.get(_CSRF_COOKIE)
            if not widget and cookie_csrf != csrf:
                raise PluginError(
                    "invalid_request", "The connection request could not be verified."
                )
            intent = intents.verify(state, csrf, purpose="connect")
            username = _form_value(form.get("username"))
            password = _form_value(form.get("password"))
            if not username or not password:
                raise PluginError("invalid_request", "Username and password are required.")
        except PluginError as error:
            return _message(error.message, 400, cors=widget)

        client = factory()
        try:
            await authenticate_alma(client, username, password)
        except Exception:
            close_alma(client)
            return _message(
                "Alma could not be connected. Check the credentials and try again.",
                401,
                cors=widget,
            )
        finally:
            del username, password
        try:
            intents.consume(intent.state, intent.csrf_token, purpose="connect")
        except PluginError as error:
            close_alma(client)
            return _message(error.message, 400, cors=widget)
        attempt_limiter.clear(client_key)
        try:
            sessions.put(intent.subject, client)
        except PluginError:
            close_alma(client)
            return _message(
                "Alma authenticated, but the secure session could not be stored. "
                "Try again later.",
                503,
                cors=widget,
            )
        return _message(
            "Alma connected. You can close this page and return to the agent.",
            200,
            cors=widget,
        )

    async def disconnect_form(request: Request) -> Response:
        return _form_response(
            request, intents, purpose="disconnect", heading="Disconnect Alma"
        )

    async def disconnect(request: Request) -> Response:
        widget = False
        try:
            form = await request.form()
            widget = _form_value(form.get("channel")) == "widget"
            if not _valid_request_origin(request, settings, widget=widget):
                return _message("Request rejected.", 403, cors=widget)
            state = _form_value(form.get("state"))
            csrf = _form_value(form.get("csrf_token"))
            cookie_csrf = request.cookies.get(_CSRF_COOKIE)
            if not widget and cookie_csrf != csrf:
                raise PluginError(
                    "invalid_request", "The disconnect request could not be verified."
                )
            intent = intents.consume(state, csrf, purpose="disconnect")
        except PluginError as error:
            return _message(error.message, 400, cors=widget)
        sessions.disconnect(intent.subject)
        return _message(
            "Alma disconnected. The encrypted session was removed.", 200, cors=widget
        )

    async def widget_preflight(_: Request) -> Response:
        return Response(status_code=204, headers=_WIDGET_CORS_HEADERS)

    return [
        Route("/connect/alma", connect_form, methods=["GET"]),
        Route("/connect/alma", connect, methods=["POST"]),
        Route("/connect/alma", widget_preflight, methods=["OPTIONS"]),
        Route("/disconnect/alma", disconnect_form, methods=["GET"]),
        Route("/disconnect/alma", disconnect, methods=["POST"]),
        Route("/disconnect/alma", widget_preflight, methods=["OPTIONS"]),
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


def _valid_request_origin(request: Request, settings: Settings, *, widget: bool) -> bool:
    origin = request.headers.get("origin", "")
    if not widget:
        # Sandboxed browsers can serialize a same-site form submission as `null`.
        # The one-time state and double-submit token remain required below.
        return origin in {*settings.origins, "null"}
    parsed = urlparse(origin)
    return parsed.scheme == "https" and bool(parsed.netloc)


def _form_value(value: object) -> str:
    return value if isinstance(value, str) else ""


def _message(message: str, status_code: int, *, cors: bool = False) -> HTMLResponse:
    body = f"<!doctype html><html><body><main><p>{escape(message)}</p></main></body></html>"
    headers = {**_SECURITY_HEADERS, **(_WIDGET_CORS_HEADERS if cors else {})}
    return HTMLResponse(body, status_code=status_code, headers=headers)
