from __future__ import annotations

from urllib.parse import urljoin, urlsplit

from tuebingen_plugin.errors import PluginError

ILIAS_ORIGIN = "https://ovidius.uni-tuebingen.de"
ALMA_ORIGIN = "https://alma.uni-tuebingen.de"


def require_university_building_path(value: str) -> str:
    path = value.strip()
    parsed = urlsplit(path)
    if (
        not path.startswith("/")
        or path.startswith("//")
        or parsed.scheme
        or parsed.netloc
        or "\\" in path
    ):
        raise PluginError(
            "invalid_argument",
            "Use a relative building path returned by public_buildings.",
        )
    return path


def require_ilias_target(value: str) -> str:
    target = value.strip()
    if not target or "\\" in target:
        raise _invalid_ilias_target()
    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc:
        if not _is_allowed_https_url(target, ILIAS_ORIGIN):
            raise _invalid_ilias_target()
    elif target.startswith("//"):
        raise _invalid_ilias_target()
    return target


def require_alma_url(value: str) -> str:
    target = value.strip()
    if not _is_allowed_https_url(target, ALMA_ORIGIN):
        raise PluginError(
            "invalid_argument",
            "Use an HTTPS module URL returned by public_search_modules.",
        )
    return target


def require_same_origin_redirect(source_url: str, location: str, origin: str) -> None:
    target = urljoin(source_url, location)
    if not _is_allowed_https_url(target, origin):
        raise PluginError(
            "upstream_unavailable",
            "The university service attempted an unsafe cross-origin redirect.",
        )


def _is_allowed_https_url(value: str, origin: str) -> bool:
    candidate = urlsplit(value)
    allowed = urlsplit(origin)
    return (
        candidate.scheme == "https"
        and candidate.hostname == allowed.hostname
        and candidate.port in {None, 443}
        and candidate.username is None
        and candidate.password is None
    )


def _invalid_ilias_target() -> PluginError:
    return PluginError(
        "invalid_argument",
        "Use an ILIAS path or an HTTPS URL on ovidius.uni-tuebingen.de.",
    )
