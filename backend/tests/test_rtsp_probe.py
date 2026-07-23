"""Hermetic tests for the RTSP connectivity probe. No real RTSP server: the
failure path uses a guaranteed-fast-refusing local address, and the success /
partial-failure paths use a fake cv2-module stand-in so nothing here touches
the network or the real cv2.VideoCapture."""
import numpy as np

import app.pipeline.rtsp_probe as rtsp_probe
from app.pipeline.rtsp_probe import probe_rtsp_connection


def test_probe_fails_fast_against_an_unreachable_address():
    # Port 1 is a reserved, essentially never-bound port -- connecting there
    # is refused immediately rather than timing out, keeping this test fast
    # and deterministic without mocking anything.
    result = probe_rtsp_connection("rtsp://127.0.0.1:1/nonexistent", timeout_s=1.0)
    assert result.ok is False
    assert "Could not open" in result.message


class _FakeCapture:
    def __init__(self, opened: bool, frame, fps: float = 25.0):
        self._opened = opened
        self._frame = frame
        self._fps = fps
        self.released = False

    def set(self, prop, value):
        return True

    def isOpened(self):
        return self._opened

    def read(self):
        if self._frame is None:
            return False, None
        return True, self._frame

    def get(self, prop):
        return self._fps

    def release(self):
        self.released = True


class _FakeCv2:
    """Minimal stand-in for the `cv2` module, exposing only what
    rtsp_probe.py uses, so tests never touch the real OpenCV/network stack."""

    CAP_PROP_OPEN_TIMEOUT_MSEC = 0
    CAP_PROP_READ_TIMEOUT_MSEC = 0
    CAP_PROP_FPS = 0

    def __init__(self, capture: _FakeCapture):
        self._capture = capture

    def VideoCapture(self, url):
        return self._capture


def test_probe_reports_success_with_frame_dimensions(monkeypatch):
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    fake_capture = _FakeCapture(opened=True, frame=frame, fps=15.0)
    monkeypatch.setattr(rtsp_probe, "cv2", _FakeCv2(fake_capture))

    result = probe_rtsp_connection("rtsp://example.invalid/stream", timeout_s=1.0)

    assert result.ok is True
    assert result.message == "Connected successfully"
    assert result.width == 320
    assert result.height == 240
    assert result.fps == 15.0
    assert fake_capture.released is True


def test_probe_reports_failure_when_stream_never_opens(monkeypatch):
    fake_capture = _FakeCapture(opened=False, frame=None)
    monkeypatch.setattr(rtsp_probe, "cv2", _FakeCv2(fake_capture))

    result = probe_rtsp_connection("rtsp://example.invalid/stream", timeout_s=1.0)

    assert result.ok is False
    assert "Could not open" in result.message
    assert fake_capture.released is True


def test_probe_reports_failure_when_opened_but_no_frame(monkeypatch):
    fake_capture = _FakeCapture(opened=True, frame=None)
    monkeypatch.setattr(rtsp_probe, "cv2", _FakeCv2(fake_capture))

    result = probe_rtsp_connection("rtsp://example.invalid/stream", timeout_s=1.0)

    assert result.ok is False
    assert "no frame" in result.message
    assert fake_capture.released is True


def test_probe_releases_capture_even_on_exception(monkeypatch):
    class _RaisingCapture(_FakeCapture):
        def read(self):
            raise RuntimeError("simulated decode failure")

    fake_capture = _RaisingCapture(opened=True, frame=None)
    monkeypatch.setattr(rtsp_probe, "cv2", _FakeCv2(fake_capture))

    try:
        probe_rtsp_connection("rtsp://example.invalid/stream", timeout_s=1.0)
    except RuntimeError:
        pass
    assert fake_capture.released is True
