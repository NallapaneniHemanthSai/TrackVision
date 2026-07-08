"""End-to-end smoke tests against the real libraries (no mocking): confirms
the YOLO model actually loads/infers on this machine and DeepSORT actually
keeps a stable ID for the same object across frames.

The DeepSORT test uses the MobileNet re-id weights shipped inside the
deep-sort-realtime package (no network), so it stays hermetic and runs in CI.
The YOLO test downloads ~18MB of weights on first run, so it is marked `model`
and excluded from the default CI run."""
import numpy as np
import pytest

from app.config import settings
from app.detectors.yolo_detector import Detection, YoloDetector
from app.trackers.deepsort_tracker import DeepSortTracker


@pytest.mark.model
def test_yolo_detector_runs_inference_on_a_frame():
    detector = YoloDetector(settings.weights_path, device="cpu")
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    detections = detector.detect(frame, confidence=0.25, iou=0.45, classes=["person"])
    assert isinstance(detections, list)


def test_deepsort_tracker_assigns_and_persists_ids():
    # n_init=1 still needs 2 matched observations to confirm: the 1st call only
    # *initiates* a tentative track, the 2nd call matches+confirms it (this is
    # DeepSORT's own state machine, not our wrapper) -- so we assert from frame 2 on.
    tracker = DeepSortTracker(n_init=1)
    frame = np.zeros((480, 640, 3), dtype=np.uint8)

    det_frame1 = Detection(bbox_xyxy=(100.0, 100.0, 160.0, 220.0), confidence=0.9, class_name="person")
    tracker.update([det_frame1], frame)

    det_frame2 = Detection(bbox_xyxy=(103.0, 101.0, 163.0, 221.0), confidence=0.9, class_name="person")
    tracks_frame2 = tracker.update([det_frame2], frame)
    assert len(tracks_frame2) == 1
    first_id = tracks_frame2[0].track_id

    det_frame3 = Detection(bbox_xyxy=(106.0, 102.0, 166.0, 222.0), confidence=0.9, class_name="person")
    tracks_frame3 = tracker.update([det_frame3], frame)
    assert len(tracks_frame3) == 1
    assert tracks_frame3[0].track_id == first_id
