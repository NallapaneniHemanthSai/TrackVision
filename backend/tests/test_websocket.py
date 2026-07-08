"""WebSocket protocol tests for /ws/stream.

The validation/error paths run *before* the pipeline ever touches the YOLO
detector, so they are hermetic and run in CI with a plain TestClient (no
lifespan, no model). The full streaming path needs the real model and is
marked `model`.
"""
import pytest
from fastapi.testclient import TestClient

import app.api.routes_stream as routes_stream
from app.main import app


@pytest.fixture(autouse=True)
def reset_ws_limiter():
    routes_stream.ws_limiter.clear()
    yield
    routes_stream.ws_limiter.clear()


def test_ws_rejects_malformed_start():
    client = TestClient(app)
    with client.websocket_connect("/ws/stream") as ws:
        ws.send_json({"type": "start", "source": {"kind": "not_a_real_kind"}})
        msg = ws.receive_json()
    assert msg["type"] == "error"
    assert "Invalid start message" in msg["message"]


def test_ws_upload_source_without_video_id_errors():
    client = TestClient(app)
    with client.websocket_connect("/ws/stream") as ws:
        ws.send_json({"type": "start", "source": {"kind": "upload"}, "config": {}})
        msg = ws.receive_json()
    assert msg["type"] == "error"
    assert "video_id" in msg["message"]


def test_ws_rtsp_source_without_url_errors():
    client = TestClient(app)
    with client.websocket_connect("/ws/stream") as ws:
        ws.send_json({"type": "start", "source": {"kind": "rtsp"}, "config": {}})
        msg = ws.receive_json()
    assert msg["type"] == "error"
    assert "rtsp_url" in msg["message"]


def test_ws_connection_rate_limited(monkeypatch):
    # Rate limiting happens right after accept, before the detector is touched,
    # so this stays hermetic. One token, then the next connect is rejected.
    monkeypatch.setattr(routes_stream.ws_limiter, "max_events", 1)
    routes_stream.ws_limiter.clear()
    client = TestClient(app)

    with client.websocket_connect("/ws/stream"):
        pass  # consumes the single token, then disconnects

    with client.websocket_connect("/ws/stream") as ws:
        msg = ws.receive_json()
    assert msg["type"] == "error"
    assert "Too many connections" in msg["message"]


@pytest.mark.model
def test_ws_demo_stream_start_update_stop():
    # Full protocol against the real pipeline: start the synthetic demo source,
    # receive an annotated frame, hot-update config, receive another frame,
    # then stop. Needs the YOLO model, so it runs under lifespan.
    with TestClient(app) as client:
        with client.websocket_connect("/ws/stream") as ws:
            ws.send_json(
                {
                    "type": "start",
                    "source": {"kind": "demo"},
                    "config": {
                        "confidence": 0.35,
                        "iou": 0.45,
                        "classes": ["person"],
                        "line_y_fraction": 0.5,
                        "max_fps": 10,
                    },
                }
            )
            first = ws.receive_json()
            assert first["type"] == "frame"
            assert {"frame_b64", "tracks", "counts", "fps", "frame_id"}.issubset(first.keys())
            assert isinstance(first["frame_b64"], str) and first["frame_b64"]

            ws.send_json(
                {
                    "type": "update_config",
                    "config": {
                        "confidence": 0.6,
                        "iou": 0.5,
                        "classes": ["person", "car"],
                        "line_y_fraction": 0.3,
                        "max_fps": 8,
                    },
                }
            )
            second = ws.receive_json()
            assert second["type"] == "frame"
            assert second["frame_id"] >= first["frame_id"]

            ws.send_json({"type": "stop"})


@pytest.mark.model
def test_ws_bad_update_config_reports_error_and_keeps_streaming():
    # A malformed control message mid-stream must produce a client-visible error
    # AND leave the stream alive (frames keep flowing). Regression guard for the
    # old behavior where one bad message silently killed the control reader.
    valid = {
        "confidence": 0.35,
        "iou": 0.45,
        "classes": ["person"],
        "line_y_fraction": 0.5,
        "max_fps": 10,
    }
    with TestClient(app) as client:
        with client.websocket_connect("/ws/stream") as ws:
            ws.send_json({"type": "start", "source": {"kind": "demo"}, "config": valid})
            assert ws.receive_json()["type"] == "frame"

            # confidence 5.0 violates the schema bound -> reader should reject it.
            ws.send_json({"type": "update_config", "config": {**valid, "confidence": 5.0}})

            saw_error = False
            saw_frame_after_error = False
            for _ in range(40):
                msg = ws.receive_json()
                if msg["type"] == "error":
                    saw_error = True
                    assert "Invalid config update" in msg["message"]
                elif msg["type"] == "frame" and saw_error:
                    saw_frame_after_error = True
                    break

            assert saw_error, "expected a structured error for the bad update_config"
            assert saw_frame_after_error, "stream should keep sending frames after the error"

            ws.send_json({"type": "stop"})
