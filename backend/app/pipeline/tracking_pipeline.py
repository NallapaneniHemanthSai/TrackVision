"""Orchestrates one streaming session: read frame -> detect -> track ->
analytics -> annotate -> encode. One `TrackingSession` instance exists per
active WebSocket connection.
"""
from __future__ import annotations

import base64
import logging
import time
from typing import Optional

import cv2

from app.detectors.yolo_detector import YoloDetector
from app.pipeline.analytics import FPSMeter, TrackAnalyticsState
from app.pipeline.video_source import VideoSource
from app.schemas.stream import CountsOut, FrameMessage, PipelineConfig, TrackOut
from app.trackers.base import Tracker
from app.utils.drawing import draw_hud, draw_line_counter, draw_track

logger = logging.getLogger("trackvision.pipeline")


def _encode_jpeg_b64(frame) -> str:
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
    if not ok:
        raise RuntimeError("Failed to JPEG-encode frame")
    return base64.b64encode(buf.tobytes()).decode("ascii")


class TrackingSession:
    def __init__(
        self,
        source: VideoSource,
        detector: YoloDetector,
        tracker: Tracker,
        config: PipelineConfig,
        trail_length: int = 30,
    ) -> None:
        self.source = source
        self.detector = detector
        self.tracker = tracker
        self.config = config
        self.analytics = TrackAnalyticsState(trail_length=trail_length)
        self.fps_meter = FPSMeter()
        self.frame_id = 0

    def update_config(self, config: PipelineConfig) -> None:
        self.config = config

    def process_frame(self) -> Optional[FrameMessage]:
        ok, frame = True, None
        for _ in range(50):
            ok, frame = self.source.read()
            if not ok or frame is not None:
                break
            time.sleep(0.02)

        if not ok or frame is None:
            return None

        now = time.monotonic()
        fps = self.fps_meter.tick(now)

        detections = self.detector.detect(
            frame,
            confidence=self.config.confidence,
            iou=self.config.iou,
            classes=self.config.classes,
        )
        tracks = self.tracker.update(detections, frame)

        frame_h = frame.shape[0]
        track_outs: list[TrackOut] = []
        by_class: dict[str, int] = {}
        confidences: list[float] = []

        for t in tracks:
            update = self.analytics.update_track(
                t.track_id, t.centroid, now, frame_h, self.config.line_y_fraction
            )
            draw_track(frame, t.bbox_xyxy, t.track_id, t.class_name, t.confidence, update.speed_px_s, update.trail)
            by_class[t.class_name] = by_class.get(t.class_name, 0) + 1
            confidences.append(t.confidence)
            track_outs.append(
                TrackOut(
                    id=t.track_id,
                    cls=t.class_name,
                    confidence=t.confidence,
                    bbox=list(t.bbox_xyxy),
                    centroid=list(t.centroid),
                    speed_px_s=update.speed_px_s,
                    direction_deg=update.direction_deg,
                    trail=update.trail,
                )
            )

        self.analytics.prune_stale(now)
        draw_line_counter(frame, self.config.line_y_fraction, self.analytics.line_in, self.analytics.line_out)
        draw_hud(frame, fps, self.frame_id)
        self.frame_id += 1

        counts = CountsOut(
            by_class=by_class,
            active_tracks=len(tracks),
            total_unique_tracks=self.analytics.total_unique_tracks,
            line_in=self.analytics.line_in,
            line_out=self.analytics.line_out,
        )

        return FrameMessage(
            frame_id=self.frame_id,
            timestamp=now,
            frame_b64=_encode_jpeg_b64(frame),
            fps=fps,
            avg_confidence=(sum(confidences) / len(confidences)) if confidences else 0.0,
            tracks=track_outs,
            counts=counts,
        )

    def close(self) -> None:
        self.source.release()
