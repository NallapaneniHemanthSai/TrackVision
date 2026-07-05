"""Real-time tracking WebSocket.

Protocol:
  client -> server: {"type": "start", "source": {...}, "config": {...}}   (first message)
                    {"type": "update_config", "config": {...}}            (any time after)
                    {"type": "stop"}
  server -> client: {"type": "frame", frame_b64, tracks[], counts, fps, ...}
                    {"type": "error", message}
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.api.routes_config import get_default_config
from app.api.routes_videos import resolve_video_path
from app.config import settings
from app.pipeline.tracking_pipeline import TrackingSession
from app.pipeline.video_source import VideoSource, VideoSourceError
from app.schemas.stream import ErrorMessage, PipelineConfig, SourceSpec, StartMessage
from app.trackers.base import get_tracker

logger = logging.getLogger("trackvision.routes.stream")
router = APIRouter()


def _build_source(spec: SourceSpec) -> VideoSource:
    if spec.kind == "upload":
        if not spec.video_id:
            raise VideoSourceError("video_id is required for source kind='upload'")
        path = resolve_video_path(spec.video_id)
        return VideoSource(kind="upload", file_path=path)
    if spec.kind == "webcam":
        return VideoSource(kind="webcam", camera_index=spec.camera_index)
    if spec.kind == "rtsp":
        return VideoSource(kind="rtsp", rtsp_url=spec.rtsp_url)
    return VideoSource(kind="demo")


@router.websocket("/ws/stream")
async def stream(websocket: WebSocket) -> None:
    await websocket.accept()

    try:
        raw_start = await websocket.receive_json()
        start_msg = StartMessage.model_validate(raw_start)
    except WebSocketDisconnect:
        return
    except (ValidationError, ValueError) as exc:
        await websocket.send_json(ErrorMessage(message=f"Invalid start message: {exc}").model_dump())
        await websocket.close(code=1002)
        return

    try:
        # Opening a webcam retries synchronously for a few seconds (macOS
        # camera-permission dialogs aren't instant) -- run it off the event
        # loop so it doesn't stall every other connection meanwhile.
        source = await asyncio.to_thread(_build_source, start_msg.source)
    except (VideoSourceError, FileNotFoundError) as exc:
        await websocket.send_json(ErrorMessage(message=str(exc)).model_dump())
        await websocket.close(code=1011)
        return

    config = start_msg.config or get_default_config()
    detector = websocket.app.state.detector
    tracker = get_tracker(settings.tracker_name)
    session = TrackingSession(
        source=source,
        detector=detector,
        tracker=tracker,
        config=config,
        trail_length=settings.trail_length,
    )

    stop_event = asyncio.Event()

    async def reader() -> None:
        try:
            while not stop_event.is_set():
                raw = await websocket.receive_json()
                msg_type = raw.get("type")
                if msg_type == "update_config":
                    session.update_config(PipelineConfig.model_validate(raw["config"]))
                elif msg_type == "stop":
                    stop_event.set()
        except WebSocketDisconnect:
            stop_event.set()
        except Exception:
            logger.exception("Malformed control message on /ws/stream")

    reader_task = asyncio.create_task(reader())

    try:
        while not stop_event.is_set():
            loop_start = asyncio.get_running_loop().time()
            frame_msg = await asyncio.to_thread(session.process_frame)
            if frame_msg is None:
                break
            await websocket.send_json(frame_msg.model_dump())

            target_dt = 1.0 / max(session.config.max_fps, 1)
            elapsed = asyncio.get_running_loop().time() - loop_start
            if elapsed < target_dt:
                await asyncio.sleep(target_dt - elapsed)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        stop_event.set()
        reader_task.cancel()
        session.close()
        try:
            await websocket.close()
        except RuntimeError:
            pass
