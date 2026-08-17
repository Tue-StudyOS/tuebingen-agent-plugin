from __future__ import annotations

import hashlib
import hmac
from secrets import token_urlsafe

from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.routing import BaseRoute, Route

from tuebingen_plugin.config import Settings
from tuebingen_plugin.oauth_provider import SelfHostedOAuthProvider
from tuebingen_plugin.oauth_ui import login_html, message_html
from tuebingen_plugin.rate_limit import AttemptLimiter
from tuebingen_plugin.service_login import OAuthServiceConnector, close_service

_CSRF_COOKIE = "oauth_csrf"
_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'unsafe-inline'; "
        "frame-ancestors 'none'; base-uri 'none'"
    ),
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


def alma_oauth_routes(
    settings: Settings,
    *,
    provider: SelfHostedOAuthProvider,
    connectors: tuple[OAuthServiceConnector, ...],
    subject_key: bytes,
    limiter: AttemptLimiter | None = None,
) -> list[BaseRoute]:
    attempt_limiter = limiter or AttemptLimiter(max_attempts=5, window_seconds=5 * 60)

    async def login_form(request: Request) -> Response:
        request_id = request.query_params.get("request", "")
        pending = await provider.load_pending_authorization(request_id)
        if pending is None:
            return _message("This authorization request is invalid or expired.", 400)
        selected = _selected_connectors(pending.scopes, connectors)
        if not selected:
            return _message("This authorization request has no supported service.", 400)
        csrf = token_urlsafe(32)
        response = HTMLResponse(login_html(request_id, csrf, selected), headers=_HEADERS)
        response.set_cookie(
            _CSRF_COOKIE,
            csrf,
            secure=True,
            httponly=True,
            samesite="lax",
            max_age=600,
        )
        return response

    async def login(request: Request) -> Response:
        origin = request.headers.get("origin", "")
        expected_origin = str(settings.public_base_url).rstrip("/")
        # Sandboxed in-app browsers intentionally serialize their origin as `null`.
        # The unpredictable double-submit token remains the primary CSRF control.
        if origin not in {expected_origin, "null"}:
            return _message("Request rejected.", 403)
        client_key = request.client.host if request.client is not None else "unknown"
        if not attempt_limiter.allow(client_key):
            return _message("Too many login attempts. Try again later.", 429)
        try:
            form = await request.form()
            request_id = _value(form.get("request"))
            csrf = _value(form.get("csrf_token"))
        except Exception:
            return _message("Request rejected.", 400)
        if (
            not request_id
            or not hmac.compare_digest(request.cookies.get(_CSRF_COOKIE, ""), csrf)
            or await provider.load_pending_authorization(request_id) is None
        ):
            return _message("This authorization request could not be verified.", 400)
        pending = await provider.load_pending_authorization(request_id)
        if pending is None:
            return _message("This authorization request could not be verified.", 400)
        requested = _selected_connectors(pending.scopes, connectors)
        try:
            granted_scopes = _selected_scopes(form, pending.scopes)
        except ValueError as error:
            return HTMLResponse(
                login_html(request_id, csrf, requested, error=str(error)),
                status_code=400,
                headers=_HEADERS,
            )
        selected = _selected_connectors(granted_scopes, connectors)
        if not selected:
            return _message("This authorization request has no supported service.", 400)
        try:
            credentials = _credentials_for(form, selected)
        except ValueError as error:
            return HTMLResponse(
                login_html(
                    request_id,
                    csrf,
                    requested,
                    selected_scopes=granted_scopes,
                    error=str(error),
                ),
                status_code=400,
                headers=_HEADERS,
            )

        authenticated: list[tuple[OAuthServiceConnector, object]] = []
        try:
            for connector in selected:
                username, password = credentials[connector.credential_group]
                service_client = connector.client_factory()
                try:
                    await connector.authenticate(service_client, username, password)
                except Exception:
                    close_service(service_client)
                    raise
                authenticated.append((connector, service_client))
        except Exception:
            for _, service_client in authenticated:
                close_service(service_client)
            labels = ", ".join(item.label for item in selected)
            return HTMLResponse(
                login_html(
                    request_id,
                    csrf,
                    requested,
                    selected_scopes=granted_scopes,
                    error=f"{labels} rejected the credentials. Please try again.",
                ),
                status_code=401,
                headers=_HEADERS,
            )
        finally:
            subject_username = next(iter(credentials.values()))[0]
            credentials.clear()
            del username, password

        subject = derive_subject(subject_username, subject_key)
        del subject_username
        try:
            for connector, service_client in authenticated:
                connector.sessions.put(subject, service_client)
            callback = await provider.approve_authorization(
                request_id, subject=subject, scopes=granted_scopes
            )
        except Exception:
            for connector, _ in authenticated:
                connector.sessions.disconnect(subject)
            return _message("Authorization could not be completed. Try again.", 503)
        attempt_limiter.clear(client_key)
        return RedirectResponse(
            callback, status_code=302, headers={"Cache-Control": "no-store"}
        )

    return [
        Route("/oauth/university", login_form, methods=["GET"]),
        Route("/oauth/university", login, methods=["POST"]),
        Route("/oauth/alma", login_form, methods=["GET"]),
        Route("/oauth/alma", login, methods=["POST"]),
    ]


def derive_subject(username: str, key: bytes) -> str:
    normalized = username.strip().casefold().encode()
    digest = hmac.new(key, b"university-subject:" + normalized, hashlib.sha256).hexdigest()
    return f"university:{digest}"


def _message(message: str, status_code: int) -> HTMLResponse:
    return HTMLResponse(message_html(message), status_code=status_code, headers=_HEADERS)


def _value(value: object) -> str:
    return value if isinstance(value, str) else ""


def _selected_scopes(form: object, requested_scopes: list[str]) -> list[str]:
    get = getattr(form, "get", None)
    getlist = getattr(form, "getlist", None)
    if not callable(get) or not callable(getlist):
        raise ValueError("The service selection could not be read.")
    if _value(get("scope_selection")) != "1":
        return requested_scopes
    selected = [value for value in getlist("scope") if isinstance(value, str)]
    if not selected:
        raise ValueError("Choose at least one service.")
    if any(scope not in requested_scopes for scope in selected):
        raise ValueError("The service selection is invalid.")
    selected_set = set(selected)
    return [scope for scope in requested_scopes if scope in selected_set]


def _credentials_for(
    form: object,
    connectors: tuple[OAuthServiceConnector, ...],
) -> dict[str, tuple[str, str]]:
    get = getattr(form, "get", None)
    if not callable(get):
        raise ValueError("This authorization request could not be verified.")
    groups = {item.credential_group for item in connectors}
    credentials: dict[str, tuple[str, str]] = {}
    if "university" in groups:
        username = _value(get("username"))
        password = _value(get("password"))
        if not username or not password:
            raise ValueError("University credentials are required.")
        credentials["university"] = (username, password)
    if "ppi" in groups:
        username = _value(get("ppi_username"))
        password = _value(get("ppi_password"))
        if not username or not password:
            raise ValueError("PPI credentials are required.")
        credentials["ppi"] = (username, password)
    identities = {username.strip().casefold() for username, _ in credentials.values()}
    if len(identities) > 1:
        credentials.clear()
        raise ValueError("University and PPI usernames must use the same ZDV identity.")
    return credentials


def _selected_connectors(
    scopes: list[str], connectors: tuple[OAuthServiceConnector, ...]
) -> tuple[OAuthServiceConnector, ...]:
    by_scope = {connector.scope: connector for connector in connectors}
    return tuple(by_scope[scope] for scope in scopes if scope in by_scope)
