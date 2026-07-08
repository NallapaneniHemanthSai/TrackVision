"""WebSocket protocol tests for /ws/stream.

The validation/error paths run *before* the pipeline ever touches the YOLO
detector, so they are hermetic and run in CI with a plain TestClient (no
lifespan, no model). The full streaming path needs the real model and is
marked `model`.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app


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
