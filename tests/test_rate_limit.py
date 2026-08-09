from __future__ import annotations

from tuebingen_plugin.rate_limit import AttemptLimiter


def test_attempt_limiter_blocks_excess_and_resets_window() -> None:
    current = [1000.0]
    limiter = AttemptLimiter(max_attempts=2, window_seconds=60, clock=lambda: current[0])

    assert limiter.allow("client") is True
    assert limiter.allow("client") is True
    assert limiter.allow("client") is False
    assert limiter.allow("other") is True

    current[0] = 1061.0
    assert limiter.allow("client") is True


def test_attempt_limiter_can_clear_after_success() -> None:
    limiter = AttemptLimiter(max_attempts=1, window_seconds=60)
    assert limiter.allow("client") is True
    assert limiter.allow("client") is False

    limiter.clear("client")

    assert limiter.allow("client") is True
