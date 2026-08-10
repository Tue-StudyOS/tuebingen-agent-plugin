from __future__ import annotations

import pytest
from requests import Response, Session
from requests.hooks import dispatch_hook

from tuebingen_plugin.errors import PluginError
from tuebingen_plugin.public_client import default_public_client_factory
from tuebingen_plugin.session_safety import with_same_origin_redirects


class _Client:
    def __init__(self) -> None:
        self.session = Session()


def test_ilias_session_blocks_cross_origin_redirect_before_following_it() -> None:
    client = with_same_origin_redirects(
        _Client, origin="https://ovidius.uni-tuebingen.de"
    )()
    response = Response()
    response.status_code = 302
    response.url = "https://ovidius.uni-tuebingen.de/goto.php/course/42"
    response.headers["Location"] = "http://169.254.169.254/latest/meta-data"

    with pytest.raises(PluginError, match="cross-origin redirect"):
        dispatch_hook("response", client.session.hooks, response)


def test_ilias_session_allows_same_origin_redirect() -> None:
    client = with_same_origin_redirects(
        _Client, origin="https://ovidius.uni-tuebingen.de"
    )()
    response = Response()
    response.status_code = 302
    response.url = "https://ovidius.uni-tuebingen.de/goto.php/course/42"
    response.headers["Location"] = "/login.php"

    assert dispatch_hook("response", client.session.hooks, response) is response


def test_default_public_alma_session_blocks_cross_origin_redirects() -> None:
    client = default_public_client_factory()()
    response = Response()
    response.status_code = 302
    response.url = "https://alma.uni-tuebingen.de/module/42"
    response.headers["Location"] = "http://169.254.169.254/latest/meta-data"

    with pytest.raises(PluginError, match="cross-origin redirect"):
        dispatch_hook("response", client.alma.client.session.hooks, response)
