from app.utils.rate_limit import SlidingWindowRateLimiter


def test_allows_up_to_max_then_blocks():
    rl = SlidingWindowRateLimiter(max_events=3, window_seconds=10)
    assert [rl.allow("ip", now=t) for t in (0, 1, 2)] == [True, True, True]
    assert rl.allow("ip", now=3) is False  # 4th within window is blocked


def test_window_slides_and_frees_capacity():
    rl = SlidingWindowRateLimiter(max_events=2, window_seconds=10)
    assert rl.allow("ip", now=0) is True
    assert rl.allow("ip", now=1) is True
    assert rl.allow("ip", now=5) is False       # still full
    assert rl.allow("ip", now=11.1) is True      # first event (t=0) aged out


def test_keys_are_isolated():
    rl = SlidingWindowRateLimiter(max_events=1, window_seconds=10)
    assert rl.allow("a", now=0) is True
    assert rl.allow("b", now=0) is True          # different key, own budget
    assert rl.allow("a", now=0) is False


def test_blocked_event_is_not_recorded():
    # A rejected call must not consume budget, otherwise the window would never
    # recover for a client that keeps hammering.
    rl = SlidingWindowRateLimiter(max_events=1, window_seconds=10)
    assert rl.allow("ip", now=0) is True
    assert rl.allow("ip", now=1) is False
    assert rl.allow("ip", now=2) is False
    assert rl.allow("ip", now=10.5) is True      # only the t=0 event counted


def test_clear_resets_state():
    rl = SlidingWindowRateLimiter(max_events=1, window_seconds=10)
    assert rl.allow("ip", now=0) is True
    assert rl.allow("ip", now=1) is False
    rl.clear()
    assert rl.allow("ip", now=1) is True
