"""A lightweight, one-shot RTSP connectivity probe.

Deliberately separate from `video_source.py`'s `VideoSource`/`_ThreadedCapture`:
those exist to serve a continuous latest-frame-wins stream to a tracking
session, with a background thread and retry loop built for that lifecycle. A
connectivity test only needs to open the stream, read a single frame, and
report back -- spinning up the full threaded-capture machinery for that would
be a needless abstraction mismatch.

Security note: this probe lets a caller direct the server to open a network
connection to an arbitrary URL it supplies -- an SSRF shape. This is not a new
capability: `/ws/stream` already lets any client instruct the server to
connect to an arbitrary RTSP URL to start a real streaming session (same trust
boundary, no auth in front of either yet). This module doesn't expand what's
reachable, only how cheaply reachability can be checked. When auth lands
(Phase 2), both this endpoint and `/ws/stream`'s rtsp source kind need to be
gated identically.
"""
from __future__ import annotations

import cv2

from app.schemas.rtsp import RtspTestResponse


def probe_rtsp_connection(url: str, timeout_s: float) -> RtspTestResponse:
    """Synchronous and blocking -- callers on the FastAPI event loop must run
    this via `asyncio.to_thread` wrapped in an outer `asyncio.wait_for`.

    The `CAP_PROP_*_TIMEOUT_MSEC` properties set below are only honored by
    some OpenCV backends/builds (notably FFMPEG) and are not a guaranteed
    upper bound on how long the underlying native call can block -- they are
    a best effort, not a substitute for the caller's own timeout.
    """
    cap = cv2.VideoCapture(url)
    try:
        cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, timeout_s * 1000)
        cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, timeout_s * 1000)

        if not cap.isOpened():
            return RtspTestResponse(ok=False, message="Could not open the RTSP stream")

        ok, frame = cap.read()
        if not ok or frame is None:
            return RtspTestResponse(ok=False, message="Connected, but no frame was received")

        height, width = frame.shape[:2]
        fps = cap.get(cv2.CAP_PROP_FPS) or None
        return RtspTestResponse(ok=True, message="Connected successfully", width=width, height=height, fps=fps)
    finally:
        cap.release()
