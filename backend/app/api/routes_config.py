"""Runtime detection/tracking configuration (AI Configuration Panel backend).

Holds the process-wide "current default" config that new streaming sessions
start from. Each session may further override it in its own `start` message
and hot-update it via `update_config` without touching this shared default.
"""
from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.schemas.stream import ConfigResponse, PipelineConfig

router = APIRouter()

_current_config = PipelineConfig(
    confidence=settings.default_confidence,
    iou=settings.default_iou,
    classes=list(settings.default_classes),
    line_y_fraction=settings.default_line_y_fraction,
    max_fps=settings.default_max_fps,
)


def get_default_config() -> PipelineConfig:
    return _current_config.model_copy(deep=True)


@router.get("/config", response_model=ConfigResponse)
async def get_config() -> ConfigResponse:
    return ConfigResponse(device=settings.device, tracker_name=settings.tracker_name, config=_current_config)


@router.put("/config", response_model=ConfigResponse)
async def update_config(config: PipelineConfig) -> ConfigResponse:
    global _current_config
    _current_config = config
    return ConfigResponse(device=settings.device, tracker_name=settings.tracker_name, config=_current_config)
