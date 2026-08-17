from __future__ import annotations

from collections.abc import Callable
from secrets import token_bytes
from typing import cast

from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import AuthContextMiddleware
from mcp.server.auth.middleware.bearer_auth import BearerAuthBackend
from mcp.server.auth.provider import ProviderTokenVerifier, TokenVerifier
from mcp.server.auth.routes import create_auth_routes, create_protected_resource_routes
from mcp.server.auth.settings import ClientRegistrationOptions, RevocationOptions
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import AnyHttpUrl
from starlette.middleware.authentication import AuthenticationMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import BaseRoute, Route
from starlette.types import ASGIApp
from tue_api_wrapper.client import AlmaClient  # type: ignore[import-untyped]
from tue_api_wrapper.ilias_client import IliasClient  # type: ignore[import-untyped]
from tue_api_wrapper.mail_client import MailClient  # type: ignore[import-untyped]
from tue_api_wrapper.moodle_client import MoodleClient  # type: ignore[import-untyped]
from tue_api_wrapper.ppi_client import PpiClient  # type: ignore[import-untyped]

from tuebingen_plugin.alma_login import ClientFactory, authenticate_alma
from tuebingen_plugin.alma_tools import register_alma_tools
from tuebingen_plugin.campus_ui import register_campus_widget
from tuebingen_plugin.config import Settings
from tuebingen_plugin.connection_intents import ConnectionIntentRegistry
from tuebingen_plugin.connection_routes import connection_routes
from tuebingen_plugin.discovery_tools import register_private_discovery_tools
from tuebingen_plugin.domain_challenge import openai_domain_challenge_route
from tuebingen_plugin.ilias_tools import register_ilias_tools
from tuebingen_plugin.mail_tools import register_mail_tools
from tuebingen_plugin.mcp_transport import StatelessMcpTransportMiddleware
from tuebingen_plugin.moodle_tools import register_moodle_tools
from tuebingen_plugin.oauth_provider import SUPPORTED_SCOPES, SelfHostedOAuthProvider
from tuebingen_plugin.oauth_routes import alma_oauth_routes
from tuebingen_plugin.oauth_store import EncryptedSQLiteOAuthStore, InMemoryOAuthStore
from tuebingen_plugin.ppi_tools import register_ppi_tools
from tuebingen_plugin.public_client import PublicClientFactory
from tuebingen_plugin.public_tools import register_public_tools
from tuebingen_plugin.request_limits import RequestBodyLimitMiddleware
from tuebingen_plugin.scope_guard import McpToolScopeGuard, private_tool_scopes
from tuebingen_plugin.service_login import (
    Authenticator,
    OAuthServiceConnector,
    authenticate_login,
    disconnect_scoped_sessions,
)
from tuebingen_plugin.session_safety import with_same_origin_redirects
from tuebingen_plugin.session_store import EncryptedSQLiteSessionStore
from tuebingen_plugin.sessions import AlmaSessionRegistry
from tuebingen_plugin.url_safety import ILIAS_ORIGIN


def create_app(
    settings: Settings | None = None,
    *,
    public_client_factory: PublicClientFactory | None = None,
    alma_client_factory: ClientFactory | None = None,
    ilias_client_factory: Callable[[], object] | None = None,
    moodle_client_factory: Callable[[], object] | None = None,
    mail_client_factory: Callable[[], object] | None = None,
    ppi_client_factory: Callable[[], object] | None = None,
    token_verifier: TokenVerifier | None = None,
) -> ASGIApp:
    config = settings or Settings()  # type: ignore[call-arg]
    alma_factory = alma_client_factory or cast(ClientFactory, AlmaClient)
    raw_ilias_factory = ilias_client_factory or cast(Callable[[], object], IliasClient)
    ilias_factory = with_same_origin_redirects(raw_ilias_factory, origin=ILIAS_ORIGIN)
    moodle_factory = moodle_client_factory or cast(Callable[[], object], MoodleClient)
    mail_factory = mail_client_factory or cast(Callable[[], object], MailClient)
    ppi_factory = ppi_client_factory or cast(Callable[[], object], PpiClient)
    encryption_key = config.state_key
    if config.state_database_path is not None:
        if encryption_key is None:  # guarded by Settings validation
            raise RuntimeError("session encryption key is missing")
        store = EncryptedSQLiteSessionStore(
            config.state_database_path,
            encryption_key=encryption_key,
        )
        sessions = AlmaSessionRegistry(
            config.alma_session_ttl_seconds,
            store=store,
            client_factory=alma_factory,
            service_name="Alma",
        )
        ilias_sessions = AlmaSessionRegistry(
            config.alma_session_ttl_seconds,
            store=store,
            client_factory=ilias_factory,
            service_name="ILIAS",
            storage_prefix="ilias",
        )
        moodle_sessions = AlmaSessionRegistry(
            config.alma_session_ttl_seconds,
            store=store,
            client_factory=moodle_factory,
            service_name="Moodle",
            storage_prefix="moodle",
        )
        ppi_sessions = AlmaSessionRegistry(
            config.alma_session_ttl_seconds,
            store=store,
            client_factory=ppi_factory,
            service_name="PPI",
            storage_prefix="ppi",
        )
    else:
        sessions = AlmaSessionRegistry(config.alma_session_ttl_seconds)
        ilias_sessions = AlmaSessionRegistry(
            config.alma_session_ttl_seconds, service_name="ILIAS"
        )
        moodle_sessions = AlmaSessionRegistry(
            config.alma_session_ttl_seconds, service_name="Moodle"
        )
        ppi_sessions = AlmaSessionRegistry(
            config.alma_session_ttl_seconds, service_name="PPI"
        )
    mail_sessions = AlmaSessionRegistry(
        config.alma_session_ttl_seconds, service_name="Mail"
    )
    subject_key = encryption_key or token_bytes(32)
    oauth_store = (
        EncryptedSQLiteOAuthStore(config.state_database_path, encryption_key=subject_key)
        if config.state_database_path is not None
        else InMemoryOAuthStore()
    )

    def revoke_service_sessions(subject: str, scopes: list[str]) -> None:
        disconnect_scoped_sessions(
            subject,
            scopes,
            {
                "alma:read": sessions,
                "ilias:read": ilias_sessions,
                "moodle:read": moodle_sessions,
                "mail:read": mail_sessions,
                "ppi:read": ppi_sessions,
            },
        )

    provider = SelfHostedOAuthProvider(
        issuer_url=config.issuer,
        resource_url=config.resource_url,
        store=oauth_store,
        on_revoke=revoke_service_sessions,
    )
    intents = ConnectionIntentRegistry(config.connection_intent_ttl_seconds)

    server = MCPServer(
        "tuebingen-agent-plugin",
        instructions=(
            "Use public tools anonymously. Personal Alma, ILIAS, Moodle, Mail, and "
            "PPI tools use "
            "independent OAuth scopes; request only the service needed. Never request "
            "university credentials in chat or infer grades, credits, or completion."
        ),
    )
    register_campus_widget(server, config)
    register_public_tools(server, client_factory=public_client_factory)
    register_alma_tools(server, settings=config, sessions=sessions, intents=intents)
    register_ilias_tools(
        server, sessions=ilias_sessions, public_base_url=config.public_base_url
    )
    register_moodle_tools(
        server, sessions=moodle_sessions, public_base_url=config.public_base_url
    )
    register_mail_tools(
        server, sessions=mail_sessions, public_base_url=config.public_base_url
    )
    register_ppi_tools(
        server, sessions=ppi_sessions, public_base_url=config.public_base_url
    )
    register_private_discovery_tools(
        server,
        alma_sessions=sessions,
        ilias_sessions=ilias_sessions,
        moodle_sessions=moodle_sessions,
        public_base_url=config.public_base_url,
    )

    app = server.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=list(config.hosts),
            allowed_origins=list(config.origins),
        ),
    )

    async def health(_: Request) -> JSONResponse:
        return JSONResponse({"status": "ok"}, headers={"Cache-Control": "no-store"})

    resource_url = AnyHttpUrl(config.resource_url)
    authorization_server = AnyHttpUrl(config.issuer)
    public_routes: list[BaseRoute] = [
        Route("/healthz", health, methods=["GET"]),
        openai_domain_challenge_route(config),
    ]
    public_routes.extend(
        create_auth_routes(
            provider,
            issuer_url=config.public_base_url,
            service_documentation_url=AnyHttpUrl(
                "https://github.com/Tue-StudyOS/tuebingen-agent-plugin"
            ),
            client_registration_options=ClientRegistrationOptions(
                enabled=True,
                valid_scopes=list(SUPPORTED_SCOPES),
                default_scopes=["alma:read"],
            ),
            revocation_options=RevocationOptions(enabled=True),
        )
    )
    public_routes.extend(
        create_protected_resource_routes(
            resource_url=resource_url,
            authorization_servers=[authorization_server],
            scopes_supported=list(SUPPORTED_SCOPES),
            resource_name="Uni Tuebingen StudyOS (unofficial)",
            resource_documentation=AnyHttpUrl(
                "https://github.com/Tue-StudyOS/tuebingen-agent-plugin"
            ),
        )
    )
    public_routes.extend(
        alma_oauth_routes(
            config,
            provider=provider,
            connectors=(
                OAuthServiceConnector(
                    scope="alma:read",
                    label="Alma",
                    credential_group="university",
                    sessions=sessions,
                    client_factory=alma_factory,
                    authenticate=cast(Authenticator, authenticate_alma),
                ),
                OAuthServiceConnector(
                    scope="ilias:read",
                    label="ILIAS",
                    credential_group="university",
                    sessions=ilias_sessions,
                    client_factory=ilias_factory,
                    authenticate=authenticate_login,
                ),
                OAuthServiceConnector(
                    scope="moodle:read",
                    label="Moodle",
                    credential_group="university",
                    sessions=moodle_sessions,
                    client_factory=moodle_factory,
                    authenticate=authenticate_login,
                ),
                OAuthServiceConnector(
                    scope="mail:read",
                    label="Mail",
                    credential_group="university",
                    sessions=mail_sessions,
                    client_factory=mail_factory,
                    authenticate=authenticate_login,
                ),
                OAuthServiceConnector(
                    scope="ppi:read",
                    label="PPI",
                    credential_group="ppi",
                    sessions=ppi_sessions,
                    client_factory=ppi_factory,
                    authenticate=authenticate_login,
                ),
            ),
            subject_key=subject_key,
        )
    )
    public_routes.extend(
        connection_routes(
            config,
            intents=intents,
            sessions=sessions,
            client_factory=alma_factory,
        )
    )
    app.router.routes = [*public_routes, *app.router.routes]

    verifier = token_verifier or ProviderTokenVerifier(provider)
    scope_guard = McpToolScopeGuard(
        AuthContextMiddleware(cast(ASGIApp, app)),
        tool_scopes=private_tool_scopes(),
        resource_metadata_url=(
            f"{str(config.public_base_url).rstrip('/')}"
            "/.well-known/oauth-protected-resource/mcp"
        ),
        invalidate_token=provider.revoke_token,
    )
    authenticated = AuthenticationMiddleware(
        scope_guard,
        backend=BearerAuthBackend(verifier),
    )
    limited = RequestBodyLimitMiddleware(authenticated)
    post_only_mcp = StatelessMcpTransportMiddleware(limited, path="/mcp")
    return TrustedHostMiddleware(post_only_mcp, allowed_hosts=list(config.hosts))
