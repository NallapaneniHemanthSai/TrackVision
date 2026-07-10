"""Tests for the Phase 1 streaming-performance controls. The helper tests are
hermetic; the end-to-end downscale test loads the model and is marked `model`."""
import numpy as np
import pytest

from app.config import settings
from app.detectors.yolo_detector import Detection, YoloDetector
from app.pipeline.tracking_pipeline import (
    TrackingSession,
    _encode_jpeg_b64,
    counting_line_norm,
    scale_detections,
)
from app.pipeline.video_source import VideoSource
from app.schemas.annotations import Annotation
from app.schemas.stream import PipelineConfig
from app.trackers.base import get_tracker


def test_counting_line_norm_falls_back_to_horizontal():
    cfg = PipelineConfig(line_y_fraction=0.4)
    assert counting_line_norm(cfg) == ((0.0, 0.4), (1.0, 0.4))


def test_counting_line_norm_uses_annotation_when_present():
    line = Annotation.model_validate(
        {"id": "cl", "type": "line", "points": [{"x": 0.1, "y": 0.2}, {"x": 0.8, "y": 0.9}]}
    )
    cfg = PipelineConfig(counting_line=line)
    assert counting_line_norm(cfg) == ((0.1, 0.2), (0.8, 0.9))


def test_scale_detections_identity_at_factor_one():
    dets = [Detection(bbox_xyxy=(10.0, 20.0, 30.0, 40.0), confidence=0.9, class_name="person")]
    assert scale_detections(dets, 1.0) == dets


def test_scale_detections_maps_boxes_back_to_full_res():
    # Detected on a half-size frame -> multiply by 1/0.5 = 2 to recover full res.
    dets = [Detection(bbox_xyxy=(10.0, 20.0, 30.0, 40.0), confidence=0.8, class_name="car")]
    out = scale_detections(dets, 2.0)
    assert out[0].bbox_xyxy == (20.0, 40.0, 60.0, 80.0)
    assert out[0].confidence == 0.8
    assert out[0].class_name == "car"


def test_encode_jpeg_respects_quality():
    rng = np.random.default_rng(0)
    frame = rng.integers(0, 255, size=(240, 320, 3), dtype=np.uint8)
    low = _encode_jpeg_b64(frame, quality=30)
    high = _encode_jpeg_b64(frame, quality=95)
    assert isinstance(low, str) and isinstance(high, str)
    # Lower quality must produce a smaller payload for a non-trivial image.
    assert len(low) < len(high)


@pytest.mark.model
def test_process_frame_with_downscaled_inference():
    # Exercises the full downscale branch end-to-end (resize -> detect on small
    # frame -> scale boxes back -> track -> draw -> encode at custom quality).
    session = TrackingSession(
        source=VideoSource(kind="demo"),
        detector=YoloDetector(settings.weights_path, device="cpu"),
        tracker=get_tracker("deepsort"),
        config=PipelineConfig(detection_scale=0.5, jpeg_quality=60),
    )
    try:
        msg = session.process_frame()
    finally:
        session.close()
    assert msg is not None
    assert msg.frame_b64
