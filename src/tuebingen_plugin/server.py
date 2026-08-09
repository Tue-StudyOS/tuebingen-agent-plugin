from __future__ import annotations

from typing import cast

from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import AuthContextMiddleware
from mcp.server.auth.middleware.bearer_auth import BearerAuthBackend
from mcp.server.auth.provider import TokenVerifier
from mcp.server.auth.routes import create_protected_resource_routes
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import AnyHttpUrl
from starlette.middleware.authentication import AuthenticationMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import BaseRoute, Route
from starlette.types import ASGIApp
from tue_api_wrapper.client import AlmaClient  # type: ignore[import-untyped]

from tuebingen_plugin.alma_tools import ALMA_TOOL_NAMES, register_alma_tools
from tuebingen_plugin.auth import Auth0TokenVerifier
from tuebingen_plugin.config import Settings
from tuebingen_plugin.connection_intents import ConnectionIntentRegistry
from tuebingen_plugin.connection_routes import ClientFactory, connection_routes
from tuebingen_plugin.protected_tools import ProtectedToolAuthMiddleware
from tuebingen_plugin.public_tools import PublicClientFactory, register_public_tools
from tuebingen_plugin.session_store import EncryptedSQLiteSessionStore
from tuebingen_plugin.sessions import AlmaSessionRegistry


def create_app(
    settings: Settings | None = None,
    *,
    public_client_factory: PublicClientFactory | None = None,
    alma_client_factory: ClientFactory | None = None,
    token_verifier: TokenVerifier | None = None,
) -> ASGIApp:
    config = settings or Settings()  # type: ignore[call-arg]
    client_factory = alma_client_factory or cast(ClientFactory, AlmaClient)
    if config.alma_session_database_path is not None:
        encryption_key = config.session_encryption_key
        if encryption_key is None:  # guarded by Settings validation
            raise RuntimeError("session encryption key is missing")
        store = EncryptedSQLiteSessionStore(
            config.alma_session_database_path,
            encryption_key=encryption_key,
        )
        sessions = AlmaSessionRegistry(
            config.alma_session_ttl_seconds,
            store=store,
            client_factory=client_factory,
        )
    else:
        sessions = AlmaSessionRegistry(config.alma_session_ttl_seconds)
    intents = ConnectionIntentRegistry(config.connection_intent_ttl_seconds)

    server = MCPServer(
        "tuebingen-agent-plugin",
        instructions=(
            "Use public tools anonymously. For personal Alma data, call "
            "alma_connection_status and ask the user to open its browser link. "
            "Never request university credentials in chat or infer grades or credits."
        ),
    )
    register_public_tools(server, client_factory=public_client_factory)
    register_alma_tools(server, settings=config, sessions=sessions, intents=intents)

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

    resource_url = AnyHttpUrl(f"{str(config.public_base_url).rstrip('/')}/mcp")
    authorization_server = AnyHttpUrl(config.issuer)
    public_routes: list[BaseRoute] = [Route("/healthz", health, methods=["GET"])]
    public_routes.extend(
        create_protected_resource_routes(
            resource_url=resource_url,
            authorization_servers=[authorization_server],
            scopes_supported=["alma:read"],
            resource_name="University of Tuebingen Agent Plugin",
            resource_documentation=AnyHttpUrl(
                "https://github.com/Tue-StudyOS/tuebingen-agent-plugin"
            ),
        )
    )
    public_routes.extend(
        connection_routes(
            config,
            intents=intents,
            sessions=sessions,
            client_factory=client_factory,
        )
    )
    app.router.routes = [*public_routes, *app.router.routes]

    verifier = token_verifier or Auth0TokenVerifier(config)
    authenticated_context = AuthContextMiddleware(cast(ASGIApp, app))
    protected_tools = ProtectedToolAuthMiddleware(
        authenticated_context,
        protected_tools=frozenset(ALMA_TOOL_NAMES),
        required_scope="alma:read",
        resource_metadata_url=(
            f"{str(config.public_base_url).rstrip('/')}"
            "/.well-known/oauth-protected-resource/mcp"
        ),
    )
    return AuthenticationMiddleware(
        protected_tools,
        backend=BearerAuthBackend(verifier),
    )
