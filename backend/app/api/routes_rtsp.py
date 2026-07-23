"""RTSP connectivity testing -- lets the frontend validate a stream URL before
committing to a full /ws/stream session.

See app/pipeline/rtsp_probe.py for the actual probe and its docstring for a
note on the inherent SSRF trust boundary (this endpoint doesn't expand what
the server can already be told to connect to via /ws/stream) and on why an
outer timeout is still needed on top of OpenCV's own best-effort ones.
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Request

from app.config import settings
from app.pipeline.rtsp_probe import probe_rtsp_connection
from app.schemas.rtsp import RtspTestRequest, RtspTestResponse
from app.utils.rate_limit import SlidingWindowRateLimiter

logger = logging.getLogger("trackvision.routes.rtsp")
router = APIRouter()

rtsp_test_limiter = SlidingWindowRateLimiter(settings.rtsp_test_rate_max, settings.rtsp_test_rate_window_s)


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/rtsp/test", response_model=RtspTestResponse)
async def test_rtsp(body: RtspTestRequest, request: Request) -> RtspTestResponse:
    if not rtsp_test_limiter.allow(_client_key(request)):
        # 200 + ok=False (not 429) so the frontend renders this the same way
        # as any other failed test, no special-casing needed there.
        return RtspTestResponse(ok=False, message="Too many connection tests, please slow down")

    try:
        return await asyncio.wait_for(
            asyncio.to_thread(probe_rtsp_connection, body.rtsp_url, settings.rtsp_test_timeout_s),
            timeout=settings.rtsp_test_timeout_s + 2.0,
        )
    except TimeoutError:
        # Note: the underlying probe thread may still be blocked in native
        # OpenCV/FFMPEG code after this fires -- Python cannot forcibly cancel
        # a running thread. This bounds how long the *caller* waits, not the
        # worker's lifetime. Acceptable here since the endpoint is rate
        # limited (bounds how many such threads can pile up) and low-volume.
        logger.warning("RTSP test timed out after %.1fs", settings.rtsp_test_timeout_s)
        return RtspTestResponse(ok=False, message="Connection attempt timed out")
    except Exception:
        logger.exception("RTSP test probe failed unexpectedly")
        return RtspTestResponse(ok=False, message="Connection test failed")
