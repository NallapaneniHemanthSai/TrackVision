"""Wire payloads for the RTSP connectivity-test endpoint (see app/api/routes_rtsp.py)."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class RtspTestRequest(BaseModel):
    rtsp_url: str = Field(..., min_length=1, max_length=2048)


class RtspTestResponse(BaseModel):
    ok: bool
    message: str
    width: Optional[int] = None
    height: Optional[int] = None
    fps: Optional[float] = None
