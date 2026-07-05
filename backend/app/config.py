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

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent

DEFAULT_CLASSES: List[str] = [
    "person",
    "bicycle",
    "car",
    "motorcycle",
    "bus",
    "truck",
]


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
    tracker_name: str = "deepsort"

    default_confidence: float = 0.35
    default_iou: float = 0.45
    default_classes: List[str] = DEFAULT_CLASSES
    default_line_y_fraction: float = 0.5
    default_max_fps: int = 30
    trail_length: int = 30


settings = Settings()
settings.uploads_dir.mkdir(parents=True, exist_ok=True)
settings.weights_path.parent.mkdir(parents=True, exist_ok=True)
