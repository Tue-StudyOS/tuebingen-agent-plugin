from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import pytest
from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken

from tuebingen_plugin.discovery_tools import (
    DISCOVERY_TOOL_NAMES,
    register_private_discovery_tools,
    register_public_discovery_tool,
)
from tuebingen_plugin.sessions import AlmaSessionRegistry


@dataclass(frozen=True)
class _Document:
    source: str
    kind: str
    title: str
    url: str
    module_code: str
    term: str
    instructors: tuple[str, ...]
    tags: tuple[str, ...]


@dataclass(frozen=True)
class _Result:
    document: _Document
    score: float
    match_reason: str


class _DiscoveryService:
    def __init__(self, calls: list[dict[str, object]], **kwargs: object) -> None:
        self.calls = calls
        self.kwargs = kwargs

    def search(self, query: str, **kwargs: object) -> object:
        source = next(
            (
                name.removesuffix("_loader")
                for name, value in self.kwargs.items()
                if name.endswith("_loader") and value is not None
            ),
            "alma",
        )
        origins = {
            "alma": "https://alma.uni-tuebingen.de/course/42",
            "ilias": "https://ovidius.uni-tuebingen.de/goto.php?target=crs_42",
            "moodle": "https://moodle.zdv.uni-tuebingen.de/course/view.php?id=42",
        }
        self.calls.append({"query": query, **kwargs, **self.kwargs})
        return SimpleNamespace(
            results=(
                _Result(
                    document=_Document(
                        source=source,
                        kind="course",
                        title=f"{source.title()} Robotics",
                        url=origins[source],
                        module_code="ROBO-42",
                        term="Winter 2026/27",
                        instructors=("Ada Lovelace",),
                        tags=("robotics",),
                    ),
                    score=2.5,
                    match_reason="title match",
                ),
            )
        )


def _factory(calls: list[dict[str, object]]):
    def create(**kwargs: object) -> _DiscoveryService:
        return _DiscoveryService(calls, **kwargs)

    return create


def _token() -> AccessToken:
    return AccessToken(
        token="synthetic-token",  # noqa: S106
        client_id="agent",
        subject="student",
        scopes=["alma:read", "ilias:read", "moodle:read"],
    )


@pytest.fixture
def components() -> tuple[MCPServer[Any], list[dict[str, object]]]:
    server = MCPServer("discovery")
    calls: list[dict[str, object]] = []
    alma = AlmaSessionRegistry(300)
    ilias = AlmaSessionRegistry(300)
    moodle = AlmaSessionRegistry(300)
    alma.put("student", object())
    ilias.put("student", object())
    moodle.put("student", object())
    register_public_discovery_tool(server, service_factory=_factory(calls))
    register_private_discovery_tools(
        server,
        alma_sessions=alma,
        ilias_sessions=ilias,
        moodle_sessions=moodle,
        service_factory=_factory(calls),
        token_provider=_token,
    )
    return server, calls


@pytest.mark.asyncio
async def test_discovery_tools_are_source_scoped_and_read_only(
    components: tuple[MCPServer[Any], list[dict[str, object]]],
) -> None:
    tools = {item.name: item for item in await components[0].list_tools()}

    assert set(tools) == set(DISCOVERY_TOOL_NAMES)
    assert tools["public_course_discovery"].meta["securitySchemes"] == [{"type": "noauth"}]
    for source in ("alma", "ilias", "moodle"):
        tool = tools[f"{source}_course_discovery"]
        assert tool.meta["securitySchemes"] == [
            {"type": "oauth2", "scopes": [f"{source}:read"]}
        ]
    for tool in tools.values():
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "source"),
    [
        ("public_course_discovery", "alma"),
        ("alma_course_discovery", "alma"),
        ("ilias_course_discovery", "ilias"),
        ("moodle_course_discovery", "moodle"),
    ],
)
async def test_discovery_results_share_one_safe_projection(
    components: tuple[MCPServer[Any], list[dict[str, object]]],
    name: str,
    source: str,
) -> None:
    result = await components[0].call_tool(name, {"query": "robotics", "limit": 7})

    assert result.is_error is False
    record = result.structured_content["data"][0]
    assert record == {
        "source": source,
        "kind": "course",
        "title": f"{source.title()} Robotics",
        "url": {
            "alma": "https://alma.uni-tuebingen.de/course/42",
            "ilias": "https://ovidius.uni-tuebingen.de/goto.php?target=crs_42",
            "moodle": "https://moodle.zdv.uni-tuebingen.de/course/view.php?id=42",
        }[source],
        "module_code": "ROBO-42",
        "term": "Winter 2026/27",
        "instructors": ["Ada Lovelace"],
        "tags": ["robotics"],
        "score": 2.5,
        "match_reason": "title match",
    }
    call = components[1][-1]
    assert call["persist_cache"] is False
    assert call["limit"] == 7


def test_projection_drops_cross_origin_urls() -> None:
    from tuebingen_plugin.discovery_projection import safe_discovery_result

    unsafe = _Result(
        document=_Document(
            source="moodle",
            kind="course",
            title="Unsafe",
            url="http://127.0.0.1/admin",
            module_code="X",
            term="",
            instructors=(),
            tags=(),
        ),
        score=1.0,
        match_reason="query match",
    )

    assert safe_discovery_result(unsafe)["url"] is None
