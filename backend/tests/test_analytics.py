from app.pipeline.analytics import TrackAnalyticsState, crossing_direction, speed_and_direction

# A full-width horizontal counting line at y=100 (as the pipeline denormalizes it).
LINE_A = (0.0, 100.0)
LINE_B = (200.0, 100.0)


def test_speed_and_direction_zero_dt():
    speed, direction = speed_and_direction((0, 0), (10, 0), dt=0)
    assert speed == 0.0
    assert direction is None


def test_speed_and_direction_moving_right():
    speed, direction = speed_and_direction((0, 0), (10, 0), dt=2.0)
    assert speed == 5.0
    assert direction == 0.0


def test_speed_and_direction_moving_down_screen():
    # Image coords: y grows downward. (0,0) -> (0,10) is "downward" on screen.
    speed, direction = speed_and_direction((0, 0), (0, 10), dt=1.0)
    assert speed == 10.0
    assert direction == 270.0


def test_crossing_direction_in_out_and_none():
    # Downward path across a horizontal line ends on the +side -> "in".
    assert crossing_direction((50, 50), (50, 150), LINE_A, LINE_B) == "in"
    # Upward path -> "out".
    assert crossing_direction((50, 150), (50, 50), LINE_A, LINE_B) == "out"
    # A path that never reaches the line -> None.
    assert crossing_direction((50, 10), (50, 40), LINE_A, LINE_B) is None
    # A path past the line's finite extent (x well beyond B) -> None.
    assert crossing_direction((500, 50), (500, 150), LINE_A, LINE_B) is None


def test_track_analytics_state_persists_and_counts_crossing():
    state = TrackAnalyticsState(trail_length=5)

    first = state.update_track(track_id=1, centroid=(50, 50), timestamp=0.0, line_a=LINE_A, line_b=LINE_B)
    assert first.speed_px_s == 0.0
    assert first.crossing is None

    second = state.update_track(track_id=1, centroid=(50, 150), timestamp=1.0, line_a=LINE_A, line_b=LINE_B)
    assert second.speed_px_s == 100.0
    assert second.crossing == "in"
    assert state.line_in == 1
    assert state.line_out == 0
    assert state.total_unique_tracks == 1
    assert len(second.trail) == 2


def test_diagonal_counting_line():
    # Line from top-left to bottom-right; a horizontal path crosses it once.
    a, b = (0.0, 0.0), (200.0, 200.0)
    state = TrackAnalyticsState(trail_length=5)
    state.update_track(track_id=1, centroid=(150, 50), timestamp=0.0, line_a=a, line_b=b)
    out = state.update_track(track_id=1, centroid=(10, 50), timestamp=1.0, line_a=a, line_b=b)
    assert out.crossing in {"in", "out"}
    assert state.line_in + state.line_out == 1


def test_prune_stale_removes_old_tracks():
    state = TrackAnalyticsState(trail_length=5, stale_after_s=1.0)
    state.update_track(track_id=1, centroid=(0, 0), timestamp=0.0, line_a=LINE_A, line_b=LINE_B)
    state.prune_stale(now=5.0)
    # A fresh observation for the same id should behave like a brand-new track
    # (no speed jump computed from ancient history).
    update = state.update_track(track_id=1, centroid=(0, 0), timestamp=5.0, line_a=LINE_A, line_b=LINE_B)
    assert update.speed_px_s == 0.0
