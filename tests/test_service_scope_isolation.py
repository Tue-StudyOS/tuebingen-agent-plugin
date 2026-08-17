from __future__ import annotations

from dataclasses import dataclass

from starlette.applications import Starlette
from starlette.testclient import TestClient

from tuebingen_plugin.config import Settings
from tuebingen_plugin.oauth_provider import SUPPORTED_SCOPES
from tuebingen_plugin.oauth_routes import alma_oauth_routes
from tuebingen_plugin.service_login import (
    OAuthServiceConnector,
    disconnect_scoped_sessions,
)
from tuebingen_plugin.sessions import AlmaSessionRegistry


@dataclass
class _Pending:
    scopes: list[str]


class _Provider:
    def __init__(self, scopes: list[str]) -> None:
        self.pending = _Pending(scopes)
        self.approved_subject: str | None = None
        self.approved_scopes: list[str] | None = None

    async def load_pending_authorization(self, request_id: str):
        return self.pending if request_id == "request-id" else None

    async def approve_authorization(
        self, request_id: str, *, subject: str, scopes: list[str] | None = None
    ) -> str:
        assert request_id == "request-id"
        self.approved_subject = subject
        self.approved_scopes = scopes
        return "https://client.example/callback?code=approved"


class _Client:
    def __init__(self, *, reject: bool = False) -> None:
        self.reject = reject
        self.closed = False

    def close(self) -> None:
        self.closed = True


def _connector(
    scope: str,
    credential_group: str,
    clients: list[_Client],
    *,
    reject: bool = False,
) -> OAuthServiceConnector:
    async def authenticate(client: object, username: str, password: str) -> None:
        assert isinstance(client, _Client)
        assert username.casefold() == "zxabc12"
        assert password == f"{credential_group}-password"
        if client.reject:
            raise RuntimeError("rejected")

    def factory() -> object:
        client = _Client(reject=reject)
        clients.append(client)
        return client

    return OAuthServiceConnector(
        scope=scope,
        label=scope.split(":", 1)[0].upper(),
        credential_group=credential_group,  # type: ignore[arg-type]
        sessions=AlmaSessionRegistry(300, service_name=scope),
        client_factory=factory,
        authenticate=authenticate,
    )


def _app(
    provider: _Provider,
    connectors: tuple[OAuthServiceConnector, ...],
) -> Starlette:
    settings = Settings(
        public_base_url="https://plugin.example",
        allowed_hosts="plugin.example,testserver",
        allowed_origins="https://plugin.example",
    )
    return Starlette(
        routes=alma_oauth_routes(
            settings,
            provider=provider,  # type: ignore[arg-type]
            connectors=connectors,
            subject_key=b"s" * 32,
        )
    )


def test_supported_scopes_are_independently_consentable() -> None:
    assert set(SUPPORTED_SCOPES) == {
        "alma:read",
        "ilias:read",
        "moodle:read",
        "mail:read",
        "ppi:read",
    }


def test_login_form_renders_only_selected_credential_groups() -> None:
    university_clients: list[_Client] = []
    ppi_clients: list[_Client] = []
    university = _connector("alma:read", "university", university_clients)
    ppi = _connector("ppi:read", "ppi", ppi_clients)

    with TestClient(
        _app(_Provider(["alma:read"]), (university, ppi)), base_url="https://plugin.example"
    ) as client:
        university_form = client.get("/oauth/university?request=request-id").text
    with TestClient(
        _app(_Provider(["ppi:read"]), (university, ppi)), base_url="https://plugin.example"
    ) as client:
        ppi_form = client.get("/oauth/university?request=request-id").text
    with TestClient(
        _app(_Provider(["alma:read", "ppi:read"]), (university, ppi)),
        base_url="https://plugin.example",
    ) as client:
        mixed_form = client.get("/oauth/university?request=request-id").text

    assert "University password" in university_form
    assert 'name="ppi_password"' not in university_form
    assert "Separate PPI password" in ppi_form
    assert 'name="password"' not in ppi_form
    assert 'name="password"' in mixed_form
    assert 'name="ppi_password"' in mixed_form


def test_login_form_is_styled_accessible_and_explains_service_consent() -> None:
    clients: list[_Client] = []
    connectors = (
        _connector("alma:read", "university", clients),
        _connector("ilias:read", "university", clients),
        _connector("moodle:read", "university", clients),
        _connector("mail:read", "university", clients),
        _connector("ppi:read", "ppi", clients),
    )

    with TestClient(
        _app(_Provider(list(SUPPORTED_SCOPES)), connectors),
        base_url="https://plugin.example",
    ) as client:
        form = client.get("/oauth/university?request=request-id").text

    assert "Choose services" in form
    assert 'class="service-option"' in form
    assert 'name="scope"' in form
    for scope in ("alma:read", "ilias:read", "moodle:read"):
        assert f'value="{scope}" checked' in form
    for scope in ("mail:read", "ppi:read"):
        assert f'value="{scope}" checked' not in form
    assert 'autocomplete="username"' in form
    assert ":focus-visible" in form
    assert "Your password is used only to create the selected sessions" in form


def test_login_authorizes_only_the_user_selected_scope_subset() -> None:
    clients: list[_Client] = []
    connectors = tuple(
        _connector(scope, "ppi" if scope == "ppi:read" else "university", clients)
        for scope in SUPPORTED_SCOPES
    )
    provider = _Provider(list(SUPPORTED_SCOPES))

    with TestClient(
        _app(provider, connectors), base_url="https://plugin.example"
    ) as client:
        client.get("/oauth/university?request=request-id")
        response = client.post(
            "/oauth/university",
            data={
                "request": "request-id",
                "csrf_token": client.cookies["oauth_csrf"],
                "scope_selection": "1",
                "scope": ["ilias:read", "mail:read"],
                "username": "zxabc12",
                "password": "university-password",
            },
            headers={"Origin": "null"},
            follow_redirects=False,
        )

    assert response.status_code == 302
    assert len(clients) == 2
    assert provider.approved_scopes == ["ilias:read", "mail:read"]


def test_login_rejects_a_scope_not_requested_by_the_oauth_client() -> None:
    clients: list[_Client] = []
    connectors = (
        _connector("alma:read", "university", clients),
        _connector("ppi:read", "ppi", clients),
    )
    provider = _Provider(["alma:read"])

    with TestClient(
        _app(provider, connectors), base_url="https://plugin.example"
    ) as client:
        client.get("/oauth/university?request=request-id")
        response = client.post(
            "/oauth/university",
            data={
                "request": "request-id",
                "csrf_token": client.cookies["oauth_csrf"],
                "scope_selection": "1",
                "scope": "ppi:read",
                "ppi_username": "zxabc12",
                "ppi_password": "ppi-password",
            },
            headers={"Origin": "null"},
        )

    assert response.status_code == 400
    assert clients == []
    assert provider.approved_subject is None


def test_mixed_login_rejects_different_zdv_identities_before_authentication() -> None:
    clients: list[_Client] = []
    connectors = (
        _connector("alma:read", "university", clients),
        _connector("ppi:read", "ppi", clients),
    )
    provider = _Provider(["alma:read", "ppi:read"])

    with TestClient(
        _app(provider, connectors), base_url="https://plugin.example"
    ) as client:
        client.get("/oauth/university?request=request-id")
        response = client.post(
            "/oauth/university",
            data={
                "request": "request-id",
                "csrf_token": client.cookies["oauth_csrf"],
                "username": "zxabc12",
                "password": "university-password",
                "ppi_username": "zxother99",
                "ppi_password": "ppi-password",
            },
            headers={"Origin": "null"},
        )

    assert response.status_code == 400
    assert clients == []
    assert provider.approved_subject is None


def test_failed_mixed_login_closes_every_new_client() -> None:
    clients: list[_Client] = []
    connectors = (
        _connector("alma:read", "university", clients),
        _connector("ppi:read", "ppi", clients, reject=True),
    )
    provider = _Provider(["alma:read", "ppi:read"])

    with TestClient(
        _app(provider, connectors), base_url="https://plugin.example"
    ) as client:
        client.get("/oauth/university?request=request-id")
        response = client.post(
            "/oauth/university",
            data={
                "request": "request-id",
                "csrf_token": client.cookies["oauth_csrf"],
                "username": "ZXABC12",
                "password": "university-password",
                "ppi_username": "zxabc12",
                "ppi_password": "ppi-password",
            },
            headers={"Origin": "null"},
        )

    assert response.status_code == 401
    assert len(clients) == 2
    assert all(item.closed for item in clients)
    assert provider.approved_subject is None


def test_scope_revocation_disconnects_only_matching_registry() -> None:
    alma = AlmaSessionRegistry(300)
    mail = AlmaSessionRegistry(300)
    subject = "university:subject"
    alma.put(subject, _Client())
    mail.put(subject, _Client())

    disconnect_scoped_sessions(
        subject, ["mail:read"], {"alma:read": alma, "mail:read": mail}
    )

    assert alma.status(subject)["connected"] is True
    assert mail.status(subject) == {"connected": False}
