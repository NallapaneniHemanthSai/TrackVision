"""Central runtime configuration for the TrackVision backend.

Values here are the process-wide defaults. Per-session overrides (sent by the
frontend when starting a WebSocket stream) layer on top of these and never
mutate the global settings object.
"""
from __future__ import annotations

from pathlib import Path
from typing import List

import torch
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.defaults import (
    DEFAULT_CLASSES,
    DEFAULT_CONFIDENCE,
    DEFAULT_IOU,
    DEFAULT_LINE_Y_FRACTION,
    DEFAULT_MAX_FPS,
    DEFAULT_TRACKER_NAME,
    DEFAULT_TRAIL_LENGTH,
)

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent

# Re-exported for convenience; the canonical definition lives in app/defaults.py.
__all__ = ["Settings", "settings", "DEFAULT_CLASSES"]


def _default_device() -> str:
    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="TRACKVISION_", extra="ignore")

    app_name: str = "TrackVision"
    cors_origins: List[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    weights_path: Path = PROJECT_ROOT / "models" / "weights" / "yolov5su.pt"
    uploads_dir: Path = PROJECT_ROOT / "uploads"

    device: str = _default_device()
    tracker_name: str = DEFAULT_TRACKER_NAME

    default_confidence: float = DEFAULT_CONFIDENCE
    default_iou: float = DEFAULT_IOU
    default_classes: List[str] = DEFAULT_CLASSES
    default_line_y_fraction: float = DEFAULT_LINE_Y_FRACTION
    default_max_fps: int = DEFAULT_MAX_FPS
    trail_length: int = DEFAULT_TRAIL_LENGTH

    # API hardening (Phase 0.3). Rate limits are per-client-IP, in-memory.
    max_upload_bytes: int = 500 * 1024 * 1024  # 500 MB
    upload_rate_max: int = 20  # uploads per window per IP
    upload_rate_window_s: float = 60.0
    ws_rate_max: int = 30  # /ws/stream connects per window per IP
    ws_rate_window_s: float = 60.0

    # RTSP connectivity test (Phase 1).
    rtsp_test_timeout_s: float = 5.0
    rtsp_test_rate_max: int = 10  # tests per window per IP
    rtsp_test_rate_window_s: float = 60.0


settings = Settings()
settings.uploads_dir.mkdir(parents=True, exist_ok=True)
settings.weights_path.parent.mkdir(parents=True, exist_ok=True)
