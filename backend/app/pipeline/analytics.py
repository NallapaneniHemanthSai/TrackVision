"""Pure, unit-testable analytics helpers plus the small stateful objects
(per-track trail history, line-crossing counters, FPS smoothing) the tracking
pipeline needs across frames.

Everything here is computed from real pixel positions and real elapsed time.
Speed/direction are reported in pixel-space (px/s, degrees) because no camera
calibration exists yet to convert to real-world units — converting a
calibrated homography into these numbers is a documented future step, not
something faked here.
"""
from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Optional, Set, Tuple

Point = Tuple[float, float]


def speed_and_direction(prev: Point, curr: Point, dt: float) -> Tuple[float, Optional[float]]:
    """Instantaneous speed (px/s) and direction (degrees, 0=+x axis, CCW) between
    two centroid observations `dt` seconds apart."""
    if dt <= 0:
        return 0.0, None
    dx = curr[0] - prev[0]
    dy = curr[1] - prev[1]
    dist = math.hypot(dx, dy)
    if dist < 1e-6:
        return 0.0, None
    return dist / dt, math.degrees(math.atan2(-dy, dx)) % 360.0


def side_of_line(y: float, line_y: float, epsilon: float = 1.5) -> int:
    """-1 above the line, +1 below, 0 within `epsilon` px of it (treated as
    'on the line', so we don't double count on sensor/quantization jitter)."""
    if abs(y - line_y) <= epsilon:
        return 0
    return -1 if y < line_y else 1


def detect_crossing(prev_side: int, curr_side: int) -> Optional[str]:
    """Returns 'in' when crossing downward (-1 -> +1), 'out' for upward, else None."""
    if prev_side == 0 or curr_side == 0 or prev_side == curr_side:
        return None
    return "in" if prev_side < 0 else "out"


@dataclass
class _TrackState:
    trail: Deque[Point] = field(default_factory=lambda: deque(maxlen=30))
    last_side: int = 0
    last_seen: float = field(default_factory=time.monotonic)


@dataclass
class TrackUpdate:
    speed_px_s: float
    direction_deg: Optional[float]
    trail: List[List[float]]
    crossing: Optional[str]


class TrackAnalyticsState:
    """Owns all cross-frame analytics state for a single streaming session."""

    def __init__(self, trail_length: int = 30, stale_after_s: float = 10.0) -> None:
        self._trail_length = trail_length
        self._stale_after_s = stale_after_s
        self._tracks: Dict[int, _TrackState] = {}
        self._unique_ids: Set[int] = set()
        self.line_in = 0
        self.line_out = 0

    def update_track(
        self,
        track_id: int,
        centroid: Point,
        timestamp: float,
        frame_height: int,
        line_y_fraction: float,
    ) -> TrackUpdate:
        self._unique_ids.add(track_id)
        state = self._tracks.setdefault(track_id, _TrackState(trail=deque(maxlen=self._trail_length)))

        speed, direction = (0.0, None)
        crossing: Optional[str] = None
        line_y = frame_height * line_y_fraction
        curr_side = side_of_line(centroid[1], line_y)

        if state.trail:
            prev_point = state.trail[-1]
            dt = timestamp - state.last_seen
            speed, direction = speed_and_direction(prev_point, centroid, dt)
            crossing = detect_crossing(state.last_side, curr_side)
            if crossing == "in":
                self.line_in += 1
            elif crossing == "out":
                self.line_out += 1

        if curr_side != 0:
            state.last_side = curr_side
        state.trail.append(centroid)
        state.last_seen = timestamp

        return TrackUpdate(
            speed_px_s=speed,
            direction_deg=direction,
            trail=[[x, y] for x, y in state.trail],
            crossing=crossing,
        )

    def prune_stale(self, now: float) -> None:
        stale_ids = [tid for tid, s in self._tracks.items() if now - s.last_seen > self._stale_after_s]
        for tid in stale_ids:
            del self._tracks[tid]

    @property
    def total_unique_tracks(self) -> int:
        return len(self._unique_ids)


class FPSMeter:
    """Exponential-moving-average FPS estimate from wall-clock frame timestamps."""

    def __init__(self, alpha: float = 0.2) -> None:
        self._alpha = alpha
        self._last: Optional[float] = None
        self._fps = 0.0

    def tick(self, now: Optional[float] = None) -> float:
        now = now if now is not None else time.monotonic()
        if self._last is not None:
            dt = now - self._last
            if dt > 0:
                instant = 1.0 / dt
                self._fps = instant if self._fps == 0.0 else (self._alpha * instant + (1 - self._alpha) * self._fps)
        self._last = now
        return self._fps

    @property
    def value(self) -> float:
        return self._fps
