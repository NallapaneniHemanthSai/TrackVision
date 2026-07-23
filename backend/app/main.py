"""FastAPI application entrypoint. Run with:

    uvicorn app.main:app --reload --port 8000
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import routes_config, routes_health, routes_rtsp, routes_stream, routes_videos
from app.config import settings
from app.detectors.yolo_detector import YoloDetector
from app.utils.logging_config import configure_logging

configure_logging()
logger = logging.getLogger("trackvision.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Loading YOLO detector from %s (device=%s)...", settings.weights_path, settings.device)
    app.state.detector = YoloDetector(settings.weights_path, device=settings.device)
    logger.info("Detector ready.")
    yield
    logger.info("Shutting down TrackVision backend.")


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes_health.router, prefix="/api")
app.include_router(routes_videos.router, prefix="/api")
app.include_router(routes_config.router, prefix="/api")
app.include_router(routes_rtsp.router, prefix="/api")
app.include_router(routes_stream.router)
