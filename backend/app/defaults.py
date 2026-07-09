"""Canonical default values for the tracking pipeline configuration.

Single source of truth shared across the backend. `config.py` (process
settings) and `schemas/stream.py` (the PipelineConfig wire model) both import
from here so their defaults can never drift apart. The frontend mirrors these
values in `DEFAULT_PIPELINE_CONFIG` as a pre-fetch fallback, but treats the
backend's `GET /api/config` response as authoritative at runtime.

Kept intentionally dependency-free (no torch/pydantic imports) so it is cheap
to import from anywhere, including pure unit tests.
"""
from __future__ import annotations

from typing import List

DEFAULT_CONFIDENCE: float = 0.35
DEFAULT_IOU: float = 0.45
DEFAULT_CLASSES: List[str] = ["person", "bicycle", "car", "motorcycle", "bus", "truck"]
DEFAULT_LINE_Y_FRACTION: float = 0.5
DEFAULT_MAX_FPS: int = 20
DEFAULT_TRACKER_NAME: str = "deepsort"
DEFAULT_TRAIL_LENGTH: int = 30
# Streaming performance controls (Phase 1).
DEFAULT_JPEG_QUALITY: int = 80  # JPEG encode quality for streamed frames (bandwidth vs clarity)
DEFAULT_DETECTION_SCALE: float = 1.0  # detect on a frame scaled by this factor, then map boxes back
