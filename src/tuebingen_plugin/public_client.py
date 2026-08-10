from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import Annotated, Protocol, cast

import anyio
from mcp.types import ToolAnnotations
from pydantic import Field
from tue_api_wrapper.sdk.public import TuebingenPublicClient  # type: ignore[import-untyped]

from tuebingen_plugin.session_safety import add_same_origin_redirect_guard
from tuebingen_plugin.url_safety import ALMA_ORIGIN

NOAUTH = {"securitySchemes": [{"type": "noauth"}]}
READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)
Limit = Annotated[int, Field(ge=1, le=100)]


class AlmaPublic(Protocol):
    def search_modules(self, query: str, *, max_results: int = 20) -> object: ...

    def current_lectures(
        self, *, date: str | None = None, limit: int | None = 20
    ) -> object: ...

    def module_search_filters(self) -> object: ...

    def module_detail(self, detail_url: str) -> object: ...


class CampusPublic(Protocol):
    def events(self, *, query: str = "", limit: int = 24) -> object: ...

    def canteens(self, *, menu_date: str | None = None) -> object: ...

    def canteen(self, canteen_id: int, *, menu_date: str | None = None) -> object: ...

    def buildings(self) -> object: ...

    def building_detail(self, path: str) -> object: ...

    def seat_availability(self) -> object: ...

    def fitness_courses(
        self,
        *,
        query: str = "",
        area: str | None = None,
        include_unavailable: bool = False,
        limit: int = 50,
    ) -> object: ...

    def fitness_offer(self, title: str) -> object: ...

    def gym_occupancy(self) -> object: ...

    def kuf_occupancy(self) -> object: ...


class AnnyPublic(Protocol):
    def resources(
        self, *, query: str = "", page: int = 1, page_size: int = 25
    ) -> object: ...

    def resource(self, slug: str, *, visit_token: str | None = None) -> object: ...

    def start_intervals(
        self,
        *,
        resource_id: str,
        service_id: str,
        date: str,
        timezone: str = "Europe/Berlin",
    ) -> object: ...

    def service_configuration(
        self, *, resource_id: str, service_id: str, timezone: str
    ) -> object: ...

    def end_intervals(
        self,
        *,
        resource_id: str,
        service_id: str,
        date_time: str,
        timezone: str,
    ) -> object: ...

    def start_dates(
        self,
        *,
        resource_id: str,
        service_id: str,
        start_date: str,
        end_date: str,
        timezone: str,
    ) -> object: ...

    def availability_periods(
        self,
        *,
        resource_id: str,
        start_date: str,
        end_date: str,
        timezone: str,
    ) -> object: ...

    def calendar(
        self,
        *,
        resource_id: str,
        start_date: str,
        end_date: str,
        timezone: str,
    ) -> object: ...


class TimmsPublic(Protocol):
    def search(self, query: str, *, offset: int = 0, limit: int = 20) -> object: ...

    def item(self, item_id: str) -> object: ...

    def tree(
        self, *, node_id: str | None = None, node_path: str | None = None
    ) -> object: ...

    def suggest(self, term: str, *, limit: int = 8) -> object: ...

    def streams(self, item_id: str) -> object: ...


class DirectoryPublic(Protocol):
    def search(self, query: str) -> object: ...


class TalksPublic(Protocol):
    def search(self, *, query: str = "", limit: int = 16) -> object: ...

    def item(self, talk_id: int) -> object: ...


class PraxisportalPublic(Protocol):
    def filters(self) -> object: ...

    def search(
        self,
        *,
        query: str = "",
        project_type_ids: tuple[int, ...] = (),
        project_subtype_ids: tuple[int, ...] = (),
        industry_ids: tuple[int, ...] = (),
        postal_codes: tuple[str, ...] = (),
        organization_ids: tuple[int, ...] = (),
        page: int = 0,
        per_page: int = 20,
        sort: str = "newest",
    ) -> object: ...

    def project(self, project_id: int) -> object: ...

    def subscription_types(self) -> object: ...


class PublicClient(Protocol):
    alma: AlmaPublic
    anny: AnnyPublic
    campus: CampusPublic
    directory: DirectoryPublic
    praxisportal: PraxisportalPublic
    talks: TalksPublic
    timms: TimmsPublic


PublicClientFactory = Callable[[], PublicClient]


def default_public_client_factory() -> PublicClientFactory:
    def create() -> PublicClient:
        client = TuebingenPublicClient()
        add_same_origin_redirect_guard(client.alma.client, origin=ALMA_ORIGIN)
        return cast(PublicClient, client)

    return create


async def public_call(
    factory: PublicClientFactory, operation: Callable[[PublicClient], object]
) -> object:
    client = factory()
    return await anyio.to_thread.run_sync(partial(operation, client))
