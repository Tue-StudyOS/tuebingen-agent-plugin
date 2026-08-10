from __future__ import annotations

import hashlib
import hmac
from html import escape
from secrets import token_urlsafe

from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.routing import BaseRoute, Route

from tuebingen_plugin.config import Settings
from tuebingen_plugin.oauth_provider import SelfHostedOAuthProvider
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
        response = HTMLResponse(
            _login_html(request_id, csrf, [item.label for item in selected]),
            headers=_HEADERS,
        )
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
            username = _value(form.get("username"))
            password = _value(form.get("password"))
        except Exception:
            return _message("Request rejected.", 400)
        if (
            not request_id
            or not username
            or not password
            or not hmac.compare_digest(request.cookies.get(_CSRF_COOKIE, ""), csrf)
            or await provider.load_pending_authorization(request_id) is None
        ):
            return _message("This authorization request could not be verified.", 400)
        pending = await provider.load_pending_authorization(request_id)
        if pending is None:
            return _message("This authorization request could not be verified.", 400)
        selected = _selected_connectors(pending.scopes, connectors)
        if not selected:
            return _message("This authorization request has no supported service.", 400)

        authenticated: list[tuple[OAuthServiceConnector, object]] = []
        try:
            for connector in selected:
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
            return _message(f"{labels} rejected the credentials. Please try again.", 401)
        finally:
            del password

        subject = derive_subject(username, subject_key)
        del username
        try:
            for connector, service_client in authenticated:
                connector.sessions.put(subject, service_client)
            callback = await provider.approve_authorization(request_id, subject=subject)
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


def _login_html(request_id: str, csrf: str, labels: list[str]) -> str:
    service_names = ", ".join(labels)
    heading = f"Connect {service_names}"
    return (
        "<!doctype html><html><head><meta charset=utf-8>"
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Connect University of Tübingen</title>"
        "<style>body{font:16px system-ui;margin:0;background:#f5f6f8;color:#17202a}"
        "main{max-width:28rem;margin:8vh auto;padding:2rem;background:white;"
        "border-radius:16px;box-shadow:0 8px 32px #0002}label{display:block;margin:1rem 0}"
        "input{box-sizing:border-box;width:100%;padding:.75rem;margin-top:.35rem}"
        "button{width:100%;padding:.8rem;background:#a51e37;color:white;border:0;"
        "border-radius:8px;font-weight:600}</style></head><body><main>"
        f"<h1>{escape(heading)}</h1><p>Sign in with your University account. "
        f"The service creates only the selected {escape(service_names)} session and "
        "immediately discards your password.</p>"
        '<form method="post"><input type="hidden" name="request" value="'
        f'{escape(request_id)}"><input type="hidden" name="csrf_token" value="'
        f'{escape(csrf)}"><label>University username<input name="username" '
        'autocomplete="username" required></label><label>Password<input name="password" '
        'type="password" autocomplete="current-password" required></label>'
        "<button type=submit>Connect and return</button></form>"
        "<p><small>No separate plugin account is created.</small></p></main></body></html>"
    )


def _message(message: str, status_code: int) -> HTMLResponse:
    body = f"<!doctype html><html><body><main><p>{escape(message)}</p></main></body></html>"
    return HTMLResponse(body, status_code=status_code, headers=_HEADERS)


def _value(value: object) -> str:
    return value if isinstance(value, str) else ""


def _selected_connectors(
    scopes: list[str], connectors: tuple[OAuthServiceConnector, ...]
) -> tuple[OAuthServiceConnector, ...]:
    by_scope = {connector.scope: connector for connector in connectors}
    return tuple(by_scope[scope] for scope in scopes if scope in by_scope)
