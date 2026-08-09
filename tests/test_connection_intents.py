from __future__ import annotations

import pytest

from tuebingen_plugin.connection_intents import ConnectionIntentRegistry
from tuebingen_plugin.errors import PluginError


def test_intent_is_bound_to_subject_purpose_and_csrf() -> None:
    registry = ConnectionIntentRegistry(ttl_seconds=60, clock=lambda: 1000.0)
    intent = registry.issue("auth0|student", purpose="connect")

    assert registry.peek(intent.state).subject == "auth0|student"
    consumed = registry.consume(intent.state, intent.csrf_token, purpose="connect")
    assert consumed.subject == "auth0|student"

    with pytest.raises(PluginError) as replay:
        registry.consume(intent.state, intent.csrf_token, purpose="connect")
    assert replay.value.code == "invalid_request"


def test_intent_rejects_expiry_csrf_and_wrong_purpose() -> None:
    current = [1000.0]
    registry = ConnectionIntentRegistry(ttl_seconds=60, clock=lambda: current[0])
    intent = registry.issue("subject", purpose="disconnect")

    with pytest.raises(PluginError):
        registry.consume(intent.state, "wrong", purpose="disconnect")
    with pytest.raises(PluginError):
        registry.consume(intent.state, intent.csrf_token, purpose="connect")

    current[0] = 1061.0
    with pytest.raises(PluginError) as expired:
        registry.peek(intent.state)
    assert expired.value.code == "invalid_request"
