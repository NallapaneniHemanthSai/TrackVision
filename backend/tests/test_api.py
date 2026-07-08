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
