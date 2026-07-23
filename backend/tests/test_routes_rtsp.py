"""Tests for POST /api/rtsp/test. A plain TestClient (no lifespan/model load
needed) with the probe function mocked for the fast/happy paths, plus one real
end-to-end call against a guaranteed-fast-refusing address to prove the
asyncio.to_thread/wait_for wiring itself works, not just the pure function."""
import pytest
from fastapi.testclient import TestClient

import app.api.routes_rtsp as routes_rtsp
from app.main import app
from app.schemas.rtsp import RtspTestResponse


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def reset_rtsp_limiter():
    routes_rtsp.rtsp_test_limiter.clear()
    yield
    routes_rtsp.rtsp_test_limiter.clear()


def test_rtsp_test_success(client, monkeypatch):
    monkeypatch.setattr(
        routes_rtsp,
        "probe_rtsp_connection",
        lambda url, timeout_s: RtspTestResponse(
            ok=True, message="Connected successfully", width=640, height=480, fps=25.0
        ),
    )
    r = client.post("/api/rtsp/test", json={"rtsp_url": "rtsp://example.invalid/stream"})
    assert r.status_code == 200
    assert r.json() == {
        "ok": True,
        "message": "Connected successfully",
        "width": 640,
        "height": 480,
        "fps": 25.0,
    }


def test_rtsp_test_failure(client, monkeypatch):
    monkeypatch.setattr(
        routes_rtsp,
        "probe_rtsp_connection",
        lambda url, timeout_s: RtspTestResponse(ok=False, message="Could not open the RTSP stream"),
    )
    r = client.post("/api/rtsp/test", json={"rtsp_url": "rtsp://example.invalid/stream"})
    assert r.status_code == 200
    assert r.json()["ok"] is False
    assert r.json()["message"] == "Could not open the RTSP stream"


def test_rtsp_test_rejects_empty_url(client):
    r = client.post("/api/rtsp/test", json={"rtsp_url": ""})
    assert r.status_code == 422


def test_rtsp_test_rejects_missing_field(client):
    r = client.post("/api/rtsp/test", json={})
    assert r.status_code == 422


def test_rtsp_test_rate_limited(client, monkeypatch):
    monkeypatch.setattr(routes_rtsp.rtsp_test_limiter, "max_events", 1)
    routes_rtsp.rtsp_test_limiter.clear()
    monkeypatch.setattr(
        routes_rtsp,
        "probe_rtsp_connection",
        lambda url, timeout_s: RtspTestResponse(ok=True, message="Connected successfully"),
    )
    first = client.post("/api/rtsp/test", json={"rtsp_url": "rtsp://a"})
    assert first.json()["ok"] is True

    second = client.post("/api/rtsp/test", json={"rtsp_url": "rtsp://a"})
    assert second.status_code == 200  # rate limit is a soft ok:false, not a 429
    assert second.json()["ok"] is False
    assert "Too many" in second.json()["message"]


def test_rtsp_test_end_to_end_against_unreachable_address(client, monkeypatch):
    # No mocking here -- exercises the real probe_rtsp_connection through the
    # actual asyncio.to_thread/wait_for wiring, against a port nothing listens
    # on, so it fails fast (connection refused) instead of needing the full
    # timeout window.
    monkeypatch.setattr(routes_rtsp.settings, "rtsp_test_timeout_s", 2.0)
    r = client.post("/api/rtsp/test", json={"rtsp_url": "rtsp://127.0.0.1:1/nope"})
    assert r.status_code == 200
    assert r.json()["ok"] is False
