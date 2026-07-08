"""Video upload/listing/deletion. Filesystem-backed (uploads/ dir) — no database
yet, consistent with this iteration's scope (see README roadmap)."""
from __future__ import annotations

import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile

from app.config import settings
from app.schemas.stream import VideoInfo
from app.utils.rate_limit import SlidingWindowRateLimiter

router = APIRouter()

ALLOWED_SUFFIXES = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
CHUNK_SIZE = 1024 * 1024

# Uploaded files are named `<uuid4-hex>.<ext>`, so a valid video_id is exactly
# 32 hex chars. Validating against this before any filesystem lookup makes path
# traversal via a crafted id impossible (no separators, dots, or `..` can match).
_VIDEO_ID_RE = re.compile(r"^[0-9a-f]{32}$")

upload_limiter = SlidingWindowRateLimiter(settings.upload_rate_max, settings.upload_rate_window_s)


def is_valid_video_id(video_id: str) -> bool:
    return bool(_VIDEO_ID_RE.fullmatch(video_id))


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def _enforce_upload_rate_limit(request: Request) -> None:
    if not upload_limiter.allow(_client_key(request)):
        raise HTTPException(429, "Too many uploads, please slow down")


@router.post("/videos", response_model=VideoInfo, dependencies=[Depends(_enforce_upload_rate_limit)])
async def upload_video(file: UploadFile = File(...)) -> VideoInfo:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(400, f"Unsupported file type '{suffix}'. Allowed: {sorted(ALLOWED_SUFFIXES)}")

    video_id = uuid.uuid4().hex
    dest = settings.uploads_dir / f"{video_id}{suffix}"
    total = 0
    try:
        with dest.open("wb") as out:
            while chunk := await file.read(CHUNK_SIZE):
                total += len(chunk)
                if total > settings.max_upload_bytes:
                    raise HTTPException(413, f"File exceeds the {settings.max_upload_bytes}-byte upload limit")
                out.write(chunk)
    except HTTPException:
        dest.unlink(missing_ok=True)  # don't leave a partial/oversized file behind
        raise

    return VideoInfo(video_id=video_id, filename=file.filename or dest.name, size_bytes=dest.stat().st_size)


@router.get("/videos", response_model=list[VideoInfo])
async def list_videos() -> list[VideoInfo]:
    videos = []
    for path in sorted(settings.uploads_dir.iterdir()):
        if path.is_file() and path.suffix.lower() in ALLOWED_SUFFIXES:
            videos.append(VideoInfo(video_id=path.stem, filename=path.name, size_bytes=path.stat().st_size))
    return videos


@router.delete("/videos/{video_id}", status_code=204)
async def delete_video(video_id: str) -> Response:
    if not is_valid_video_id(video_id):
        raise HTTPException(400, "Invalid video id")
    try:
        path = resolve_video_path(video_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Video not found") from exc
    path.unlink(missing_ok=True)
    return Response(status_code=204)


def resolve_video_path(video_id: str) -> Path:
    # Validate before touching the filesystem so a crafted id can never escape
    # the uploads directory.
    if not is_valid_video_id(video_id):
        raise FileNotFoundError(f"No uploaded video with id '{video_id}'")
    matches = [
        p for p in settings.uploads_dir.glob(f"{video_id}.*")
        if p.suffix.lower() in ALLOWED_SUFFIXES
    ]
    if not matches:
        raise FileNotFoundError(f"No uploaded video with id '{video_id}'")
    return matches[0]
