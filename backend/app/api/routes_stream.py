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
from app.utils.rate_limit import SlidingWindowRateLimiter

logger = logging.getLogger("trackvision.routes.stream")
router = APIRouter()

ws_limiter = SlidingWindowRateLimiter(settings.ws_rate_max, settings.ws_rate_window_s)


async def _safe_send(websocket: WebSocket, message: ErrorMessage) -> None:
    """Send an error message, ignoring failures if the socket is already gone."""
    try:
        await websocket.send_json(message.model_dump())
    except (WebSocketDisconnect, RuntimeError):
        pass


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

    client_key = websocket.client.host if websocket.client else "unknown"
    if not ws_limiter.allow(client_key):
        await _safe_send(websocket, ErrorMessage(message="Too many connections, please slow down"))
        await websocket.close(code=1013)  # 1013 = Try Again Later
        return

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
    # The reader task (control messages) and the main loop (frames) both send on
    # this socket. Serialize all sends through one lock so the two tasks can't
    # interleave and corrupt the ASGI send stream.
    send_lock = asyncio.Lock()

    async def send(payload: dict) -> None:
        try:
            async with send_lock:
                await websocket.send_json(payload)
        except (WebSocketDisconnect, RuntimeError):
            stop_event.set()

    async def reader() -> None:
        # A malformed control message must not kill the reader -- report it to
        # the client and keep listening so later stop/update messages still work.
        while not stop_event.is_set():
            try:
                raw = await websocket.receive_json()
            except (WebSocketDisconnect, RuntimeError):
                stop_event.set()
                return
            except Exception:  # non-JSON payload
                await send(ErrorMessage(message="Expected a JSON control message").model_dump())
                continue

            msg_type = raw.get("type") if isinstance(raw, dict) else None
            if msg_type == "update_config":
                try:
                    session.update_config(PipelineConfig.model_validate(raw.get("config")))
                except ValidationError as exc:
                    await send(ErrorMessage(message=f"Invalid config update: {exc}").model_dump())
            elif msg_type == "stop":
                stop_event.set()
            else:
                await send(ErrorMessage(message=f"Unknown message type: {msg_type!r}").model_dump())

    reader_task = asyncio.create_task(reader())

    try:
        while not stop_event.is_set():
            loop_start = asyncio.get_running_loop().time()
            frame_msg = await asyncio.to_thread(session.process_frame)
            if frame_msg is None:
                break
            await send(frame_msg.model_dump())

            target_dt = 1.0 / max(session.config.max_fps, 1)
            elapsed = asyncio.get_running_loop().time() - loop_start
            if elapsed < target_dt:
                await asyncio.sleep(target_dt - elapsed)
    except (WebSocketDisconnect, RuntimeError) as exc:
        logger.info("Stream loop ended for %s: %s", client_key, exc)
    finally:
        stop_event.set()
        reader_task.cancel()
        session.close()
        try:
            await websocket.close()
        except RuntimeError:
            pass
