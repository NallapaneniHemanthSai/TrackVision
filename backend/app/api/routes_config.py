"""Read-only default detection/tracking configuration.

`GET /api/config` returns the pipeline defaults derived directly from
`Settings` (the single source of truth). There is deliberately no mutable
process-global default and no PUT: each streaming session carries its own
config in the `start` message and hot-updates it over the WebSocket, so a
shared, persisted default added nothing but confusion for a single-process,
no-auth deployment. A user-scoped default belongs with Phase 2 persistence.
"""
from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.schemas.stream import ConfigResponse, PipelineConfig

router = APIRouter()


def get_default_config() -> PipelineConfig:
    return PipelineConfig(
        confidence=settings.default_confidence,
        iou=settings.default_iou,
        classes=list(settings.default_classes),
        line_y_fraction=settings.default_line_y_fraction,
        max_fps=settings.default_max_fps,
    )


@router.get("/config", response_model=ConfigResponse)
async def get_config() -> ConfigResponse:
    return ConfigResponse(
        device=settings.device,
        tracker_name=settings.tracker_name,
        config=get_default_config(),
    )
