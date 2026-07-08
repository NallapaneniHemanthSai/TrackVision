"""REST API tests via FastAPI's TestClient.

These use a plain (non-context-manager) TestClient so the app's lifespan does
not run -- the health/config/video endpoints don't need the YOLO detector, so
skipping the model load keeps these tests hermetic and fast. The uploads
directory is redirected to a tmp dir and the in-memory global config is
snapshotted/restored per test so nothing leaks between tests.
"""
import io

import pytest
from fastapi.testclient import TestClient

import app.api.routes_config as routes_config
import app.api.routes_videos as routes_videos
from app.config import settings
from app.defaults import DEFAULT_CLASSES, DEFAULT_MAX_FPS
from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def restore_global_config():
    snapshot = routes_config._current_config.model_copy(deep=True)
    yield
    routes_config._current_config = snapshot


@pytest.fixture(autouse=True)
def reset_upload_limiter():
    # Isolate rate-limit state so upload tests don't bleed into each other.
    routes_videos.upload_limiter.clear()
    yield
    routes_videos.upload_limiter.clear()


@pytest.fixture
def uploads_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "uploads_dir", tmp_path)
    return tmp_path


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "device" in body
    assert "tracker" in body


def test_get_config_returns_canonical_defaults(client):
    r = client.get("/api/config")
    assert r.status_code == 200
    cfg = r.json()["config"]
    assert cfg["max_fps"] == DEFAULT_MAX_FPS
    assert cfg["classes"] == DEFAULT_CLASSES


def test_put_config_updates_and_persists(client):
    new = {
        "confidence": 0.5,
        "iou": 0.4,
        "classes": ["person"],
        "line_y_fraction": 0.25,
        "max_fps": 12,
    }
    r = client.put("/api/config", json=new)
    assert r.status_code == 200
    assert r.json()["config"] == new
    # A subsequent GET reflects the updated global default.
    assert client.get("/api/config").json()["config"]["max_fps"] == 12


def test_put_config_rejects_out_of_range(client):
    bad = {
        "confidence": 5.0,  # > le=0.95
        "iou": 0.4,
        "classes": ["person"],
        "line_y_fraction": 0.5,
        "max_fps": 10,
    }
    r = client.put("/api/config", json=bad)
    assert r.status_code == 422


def test_video_upload_then_list(client, uploads_tmp):
    content = b"pretend-mp4-bytes" * 4
    r = client.post(
        "/api/videos",
        files={"file": ("clip.mp4", io.BytesIO(content), "video/mp4")},
    )
    assert r.status_code == 200
    info = r.json()
    assert info["filename"] == "clip.mp4"
    assert info["size_bytes"] == len(content)

    video_id = info["video_id"]
    assert (uploads_tmp / f"{video_id}.mp4").exists()

    listing = client.get("/api/videos").json()
    assert any(v["video_id"] == video_id for v in listing)


def test_video_upload_rejects_bad_extension(client, uploads_tmp):
    r = client.post(
        "/api/videos",
        files={"file": ("malware.txt", io.BytesIO(b"x"), "text/plain")},
    )
    assert r.status_code == 400
    # Nothing should have been written for a rejected upload.
    assert list(uploads_tmp.iterdir()) == []


def _upload(client, content=b"video-bytes", name="clip.mp4", mime="video/mp4"):
    return client.post("/api/videos", files={"file": (name, io.BytesIO(content), mime)})


def test_delete_video(client, uploads_tmp):
    video_id = _upload(client).json()["video_id"]
    assert (uploads_tmp / f"{video_id}.mp4").exists()

    r = client.delete(f"/api/videos/{video_id}")
    assert r.status_code == 204
    assert not (uploads_tmp / f"{video_id}.mp4").exists()
    assert client.get("/api/videos").json() == []


def test_delete_missing_video_returns_404(client, uploads_tmp):
    # Well-formed id (32 hex) but no such file.
    r = client.delete(f"/api/videos/{'a' * 32}")
    assert r.status_code == 404


def test_delete_invalid_video_id_returns_400(client, uploads_tmp):
    # IDs that reach the handler but fail the 32-lowercase-hex check. (A path
    # like "../../etc/passwd" is normalized away by URL routing before it ever
    # reaches here; traversal via resolve_video_path is covered separately.)
    for bad in ["not-hex", "abc", "A" * 32, "a" * 31, "a" * 33]:
        r = client.delete(f"/api/videos/{bad}")
        assert r.status_code == 400, bad


def test_upload_over_size_limit_returns_413_and_cleans_up(client, uploads_tmp, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_bytes", 8)
    r = _upload(client, content=b"way-too-many-bytes-for-the-limit")
    assert r.status_code == 413
    # The partial/oversized file must not linger.
    assert list(uploads_tmp.iterdir()) == []


def test_upload_rate_limited_returns_429(client, uploads_tmp, monkeypatch):
    monkeypatch.setattr(routes_videos.upload_limiter, "max_events", 2)
    routes_videos.upload_limiter.clear()
    assert _upload(client).status_code == 200
    assert _upload(client).status_code == 200
    assert _upload(client).status_code == 429  # third within the window is blocked


def test_is_valid_video_id_blocks_traversal():
    assert routes_videos.is_valid_video_id("a" * 32) is True
    for bad in ["../../etc/passwd", "..", "abc.mp4", "a" * 31, "a" * 33, "g" * 32, ""]:
        assert routes_videos.is_valid_video_id(bad) is False


def test_resolve_video_path_rejects_traversal(uploads_tmp):
    with pytest.raises(FileNotFoundError):
        routes_videos.resolve_video_path("../../../etc/passwd")
