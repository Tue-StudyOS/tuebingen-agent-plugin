from __future__ import annotations

from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.routing import Route

from tuebingen_plugin.config import Settings

_HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
}


def openai_domain_challenge_route(settings: Settings) -> Route:
    async def challenge(_: Request) -> PlainTextResponse:
        if settings.openai_apps_challenge is None:
            return PlainTextResponse("Not found", status_code=404, headers=_HEADERS)
        return PlainTextResponse(settings.openai_apps_challenge, headers=_HEADERS)

    return Route("/.well-known/openai-apps-challenge", challenge, methods=["GET"])
