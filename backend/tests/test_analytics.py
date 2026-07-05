from app.pipeline.analytics import TrackAnalyticsState, detect_crossing, side_of_line, speed_and_direction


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


def test_side_of_line_and_epsilon_band():
    assert side_of_line(10, 100) == -1
    assert side_of_line(200, 100) == 1
    assert side_of_line(100.5, 100) == 0


def test_detect_crossing_in_and_out():
    assert detect_crossing(-1, 1) == "in"
    assert detect_crossing(1, -1) == "out"
    assert detect_crossing(-1, -1) is None
    assert detect_crossing(0, 1) is None


def test_track_analytics_state_persists_and_counts_crossing():
    state = TrackAnalyticsState(trail_length=5)

    first = state.update_track(track_id=1, centroid=(50, 50), timestamp=0.0, frame_height=200, line_y_fraction=0.5)
    assert first.speed_px_s == 0.0
    assert first.crossing is None

    second = state.update_track(track_id=1, centroid=(50, 150), timestamp=1.0, frame_height=200, line_y_fraction=0.5)
    assert second.speed_px_s == 100.0
    assert second.crossing == "in"
    assert state.line_in == 1
    assert state.line_out == 0
    assert state.total_unique_tracks == 1
    assert len(second.trail) == 2


def test_prune_stale_removes_old_tracks():
    state = TrackAnalyticsState(trail_length=5, stale_after_s=1.0)
    state.update_track(track_id=1, centroid=(0, 0), timestamp=0.0, frame_height=200, line_y_fraction=0.5)
    state.prune_stale(now=5.0)
    # A fresh observation for the same id should behave like a brand-new track
    # (no speed jump computed from ancient history).
    update = state.update_track(track_id=1, centroid=(0, 0), timestamp=5.0, frame_height=200, line_y_fraction=0.5)
    assert update.speed_px_s == 0.0
