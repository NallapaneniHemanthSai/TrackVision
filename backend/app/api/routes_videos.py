"""Video upload/listing. Filesystem-backed (uploads/ dir) — no database yet,
consistent with this iteration's scope (see README roadmap)."""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.config import settings
from app.schemas.stream import VideoInfo

router = APIRouter()

ALLOWED_SUFFIXES = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
CHUNK_SIZE = 1024 * 1024


@router.post("/videos", response_model=VideoInfo)
async def upload_video(file: UploadFile = File(...)) -> VideoInfo:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(400, f"Unsupported file type '{suffix}'. Allowed: {sorted(ALLOWED_SUFFIXES)}")

    video_id = uuid.uuid4().hex
    dest = settings.uploads_dir / f"{video_id}{suffix}"
    with dest.open("wb") as out:
        while chunk := await file.read(CHUNK_SIZE):
            out.write(chunk)

    return VideoInfo(video_id=video_id, filename=file.filename or dest.name, size_bytes=dest.stat().st_size)


@router.get("/videos", response_model=list[VideoInfo])
async def list_videos() -> list[VideoInfo]:
    videos = []
    for path in sorted(settings.uploads_dir.iterdir()):
        if path.is_file() and path.suffix.lower() in ALLOWED_SUFFIXES:
            videos.append(VideoInfo(video_id=path.stem, filename=path.name, size_bytes=path.stat().st_size))
    return videos


def resolve_video_path(video_id: str) -> Path:
    matches = [
        p for p in settings.uploads_dir.glob(f"{video_id}.*")
        if p.suffix.lower() in ALLOWED_SUFFIXES
    ]
    if not matches:
        raise FileNotFoundError(f"No uploaded video with id '{video_id}'")
    return matches[0]
