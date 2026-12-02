"""Small, credential-free HTTPS reachability check for official campus services."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException, HTTPSConnection

VPN_SETUP = "https://uni-tuebingen.de/en/2178"
VPN_PORTAL = "https://eduvpn.zdv.uni-tuebingen.de/"
VPN_APP = "https://app.eduvpn.org/"
SERVICE_STATUS = (
    "https://uni-tuebingen.de/en/facilities/zentrum-fuer-datenverarbeitung/"
    "it-security-incident/"
)
TARGETS = (
    ("Alma", "alma.uni-tuebingen.de", "/alma/"),
    ("ILIAS", "ovidius.uni-tuebingen.de", "/"),
    ("Moodle", "moodle.zdv.uni-tuebingen.de", "/"),
)


def probe(target: tuple[str, str, str]) -> dict[str, int | str]:
    name, host, path = target
    connection = HTTPSConnection(host, timeout=4)
    try:
        # Fixed destinations, verified TLS, no credentials or redirects.
        connection.request("HEAD", path)
        status = connection.getresponse().status
    except (OSError, HTTPException):
        return {"service": name, "status": "unreachable"}
    finally:
        connection.close()
    if status in {401, 403, 407, 451}:
        state = "access_restricted"
    elif status >= 500 or status == 429:
        state = "temporarily_unavailable"
    elif status >= 400 and status not in {405, 501}:
        state = "endpoint_error"
    else:
        state = "endpoint_reachable"
    return {"service": name, "status": state, "http_status": status}


def campus_reachability() -> dict[str, object]:
    """Check official campus hosts, without diagnosing VPN state or logging in."""
    with ThreadPoolExecutor(max_workers=3) as pool:
        services = list(pool.map(probe, TARGETS))
    return {
        "services": services,
        "vpn_setup": VPN_SETUP,
        "vpn_portal": VPN_PORTAL,
        "vpn_client_downloads": VPN_APP,
        "university_service_status": SERVICE_STATUS,
        "interpretation": (
            "Endpoint reachability does not establish a working account session or detect "
            "VPN state. If access is blocked off campus, connect the official University "
            "eduVPN with its required second factor on this computer and retry."
        ),
    }
