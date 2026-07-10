"""Pydantic payloads exchanged over the /ws/stream WebSocket and config REST endpoints."""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.defaults import (
    DEFAULT_CLASSES,
    DEFAULT_CONFIDENCE,
    DEFAULT_DETECTION_SCALE,
    DEFAULT_IOU,
    DEFAULT_JPEG_QUALITY,
    DEFAULT_LINE_Y_FRACTION,
    DEFAULT_MAX_FPS,
)
from app.schemas.annotations import Annotation, ensure_unique_ids


class SourceSpec(BaseModel):
    kind: Literal["webcam", "upload", "rtsp", "demo"]
    camera_index: int = 0
    video_id: Optional[str] = None
    rtsp_url: Optional[str] = None


class PipelineConfig(BaseModel):
    confidence: float = Field(DEFAULT_CONFIDENCE, ge=0.05, le=0.95)
    iou: float = Field(DEFAULT_IOU, ge=0.05, le=0.95)
    classes: List[str] = Field(default_factory=lambda: list(DEFAULT_CLASSES))
    # Retained as the fallback/default counting line (a full-width horizontal
    # line) when `counting_line` is not supplied -- keeps older clients working.
    line_y_fraction: float = Field(DEFAULT_LINE_Y_FRACTION, ge=0.0, le=1.0)
    max_fps: int = Field(DEFAULT_MAX_FPS, ge=1, le=60)
    jpeg_quality: int = Field(DEFAULT_JPEG_QUALITY, ge=30, le=95)
    detection_scale: float = Field(DEFAULT_DETECTION_SCALE, ge=0.25, le=1.0)
    # Interactive counting line (a 2-point line annotation). Overrides
    # line_y_fraction when present.
    counting_line: Optional[Annotation] = None
    # Polygon zones -- domain foundation for Phase 3 alert rules.
    zones: List[Annotation] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_annotations(self) -> "PipelineConfig":
        if self.counting_line is not None and self.counting_line.type != "line":
            raise ValueError("counting_line must be a 'line' annotation")
        for zone in self.zones:
            if zone.type != "polygon":
                raise ValueError("zones must be 'polygon' annotations")
        all_annotations = self.zones + ([self.counting_line] if self.counting_line else [])
        ensure_unique_ids(all_annotations)
        return self


class StartMessage(BaseModel):
    type: Literal["start"] = "start"
    source: SourceSpec
    config: PipelineConfig = Field(default_factory=PipelineConfig)


class TrackOut(BaseModel):
    id: int
    cls: str
    confidence: float
    bbox: List[float]
    centroid: List[float]
    speed_px_s: float
    direction_deg: Optional[float]
    trail: List[List[float]]


class CountsOut(BaseModel):
    by_class: dict[str, int]
    active_tracks: int
    total_unique_tracks: int
    line_in: int
    line_out: int


class FrameMessage(BaseModel):
    type: Literal["frame"] = "frame"
    frame_id: int
    timestamp: float
    frame_b64: str
    fps: float
    avg_confidence: float
    tracks: List[TrackOut]
    counts: CountsOut


class ErrorMessage(BaseModel):
    type: Literal["error"] = "error"
    message: str


class VideoInfo(BaseModel):
    video_id: str
    filename: str
    size_bytes: int


class ConfigResponse(BaseModel):
    device: str
    tracker_name: str
    config: PipelineConfig
