from __future__ import annotations

from mcp.server.auth.middleware.auth_context import AuthContextMiddleware
from mcp.server.auth.middleware.bearer_auth import BearerAuthBackend
from mcp.server.auth.provider import TokenVerifier
from starlette.middleware.authentication import AuthenticationMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp

from tuebingen_plugin.config import Settings
from tuebingen_plugin.mcp_transport import StatelessMcpTransportMiddleware
from tuebingen_plugin.oauth_provider import SelfHostedOAuthProvider
from tuebingen_plugin.request_limits import RequestBodyLimitMiddleware
from tuebingen_plugin.scope_guard import McpToolScopeGuard, private_tool_scopes


def secure_transport(
    app: ASGIApp,
    *,
    config: Settings,
    verifier: TokenVerifier,
    provider: SelfHostedOAuthProvider,
) -> ASGIApp:
    """Apply the existing MCP request, authentication and service-scope guards."""
    scope_guard = McpToolScopeGuard(
        AuthContextMiddleware(app),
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
