"""Unified video ingestion for webcam, uploaded files, RTSP streams and a
synthetic demo feed.

Real capture (webcam/upload/rtsp) all go through `cv2.VideoCapture` and are
read on a dedicated background thread so a slow consumer never causes the
decoder to fall behind and backlog stale frames — the latest frame is always
what gets served next, which matters most for RTSP/webcam live feeds.
"""
from __future__ import annotations

import logging
import math
import threading
import time
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger("trackvision.video_source")


class VideoSourceError(RuntimeError):
    pass


class _ThreadedCapture:
    """Runs cv2.VideoCapture.read() on a background thread, always exposing
    only the most recently decoded frame."""

    def __init__(self, capture_target, is_live: bool, open_retry_attempts: int = 0) -> None:
        self._cap = cv2.VideoCapture(capture_target)
        attempts_left = open_retry_attempts
        while not self._cap.isOpened() and attempts_left > 0:
            # On macOS, the first VideoCapture() call against a camera the OS
            # hasn't authorized yet triggers an async permission dialog and
            # returns closed immediately -- it does not wait for the user's
            # answer. Retrying for a few seconds gives them a chance to click
            # "Allow" before we give up, instead of forcing a manual retry.
            logger.info("Camera not yet available (permission pending?), retrying...")
            time.sleep(1.0)
            self._cap.release()
            self._cap = cv2.VideoCapture(capture_target)
            attempts_left -= 1
        if not self._cap.isOpened():
            raise VideoSourceError(f"Could not open video source: {capture_target!r}")
        self.is_live = is_live
        self.fps = self._cap.get(cv2.CAP_PROP_FPS) or 0.0

        self._lock = threading.Lock()
        self._frame: Optional[np.ndarray] = None
        self._ok = True
        self._stopped = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while not self._stopped:
            ok, frame = self._cap.read()
            if not ok:
                with self._lock:
                    self._ok = False
                if self.is_live:
                    time.sleep(0.05)
                    continue
                return
            with self._lock:
                self._frame = frame
                self._ok = True
            if not self.is_live:
                # For file playback, pace reads to the source's own FPS so we
                # don't burn through the file far faster than real time.
                time.sleep(max(1.0 / self.fps, 0.001) if self.fps > 0 else 0.03)

    def read(self) -> tuple[bool, Optional[np.ndarray]]:
        with self._lock:
            return self._ok, (self._frame.copy() if self._frame is not None else None)

    def release(self) -> None:
        self._stopped = True
        self._thread.join(timeout=1.0)
        self._cap.release()


class _DemoCapture:
    """Synthetic moving-shapes feed. Useful for exercising the full
    capture -> detect -> track -> stream pipeline without camera/file access.
    Real YOLO detections are not expected against this feed."""

    WIDTH, HEIGHT = 640, 480

    def __init__(self) -> None:
        self._start = time.monotonic()
        self.is_live = True
        self.fps = 20.0

    def read(self) -> tuple[bool, np.ndarray]:
        t = time.monotonic() - self._start
        frame = np.full((self.HEIGHT, self.WIDTH, 3), (30, 30, 30), dtype=np.uint8)

        cx = int(self.WIDTH / 2 + (self.WIDTH / 2 - 40) * math.sin(t * 0.6))
        cy = int(self.HEIGHT / 2 + (self.HEIGHT / 2 - 40) * math.cos(t * 0.4))
        cv2.rectangle(frame, (cx - 30, cy - 60), (cx + 30, cy + 60), (60, 180, 255), -1)

        bx = int((self.WIDTH - 80) * ((math.sin(t * 0.9) + 1) / 2)) + 40
        cv2.circle(frame, (bx, self.HEIGHT - 60), 25, (80, 220, 120), -1)

        cv2.putText(
            frame,
            "TrackVision demo feed (no real detections expected)",
            (10, 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (220, 220, 220),
            1,
            cv2.LINE_AA,
        )
        time.sleep(1.0 / self.fps)
        return True, frame

    def release(self) -> None:
        return None


class VideoSource:
    def __init__(
        self,
        kind: str,
        camera_index: int = 0,
        file_path: Optional[Path] = None,
        rtsp_url: Optional[str] = None,
    ) -> None:
        self.kind = kind
        if kind == "webcam":
            self._impl = _ThreadedCapture(camera_index, is_live=True, open_retry_attempts=5)
        elif kind == "rtsp":
            if not rtsp_url:
                raise VideoSourceError("rtsp_url is required for kind='rtsp'")
            self._impl = _ThreadedCapture(rtsp_url, is_live=True)
        elif kind == "upload":
            if not file_path or not file_path.exists():
                raise VideoSourceError(f"Uploaded video not found: {file_path}")
            self._impl = _ThreadedCapture(str(file_path), is_live=False)
        elif kind == "demo":
            self._impl = _DemoCapture()
        else:
            raise VideoSourceError(f"Unknown source kind: {kind}")

    @property
    def is_live(self) -> bool:
        return self._impl.is_live

    def read(self) -> tuple[bool, Optional[np.ndarray]]:
        return self._impl.read()

    def release(self) -> None:
        self._impl.release()
