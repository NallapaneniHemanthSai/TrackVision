"""DeepSORT tracker backed by the `deep-sort-realtime` package.

That library already implements everything the spec asks for: Kalman-filter
motion prediction, Hungarian assignment, appearance-embedding re-identification
and max-age based lost-track handling — so this class is a thin adapter that
translates our `Detection` dataclass into the library's expected format and
back into our own `Track` dataclass.
"""
from __future__ import annotations

import logging
from typing import List, Sequence

import numpy as np
from deep_sort_realtime.deepsort_tracker import DeepSort

from app.detectors.yolo_detector import Detection
from app.trackers.base import Track

logger = logging.getLogger("trackvision.tracker")


class DeepSortTracker:
    def __init__(
        self,
        max_age: int = 45,
        n_init: int = 2,
        max_cosine_distance: float = 0.3,
        nn_budget: int = 100,
        embedder: str = "mobilenet",
        embedder_gpu: bool = False,
    ) -> None:
        # Defaults tuned for real-time single-camera use (webcam/RTSP), where
        # achievable FPS is well below offline-batch speeds:
        #   - n_init=2 (not the library default of 3): confirms a track after
        #     2 consecutive matches instead of 3, so real objects show a
        #     stable ID sooner instead of flickering between "tentative" and
        #     a freshly re-initiated track on marginal frames.
        #   - max_cosine_distance=0.3 (default 0.2): the bundled MobileNetv2
        #     embedder is lightweight, not a SOTA re-id model, so its
        #     appearance distances are noisier than what the library's
        #     default strict threshold assumes -- 0.2 was rejecting valid
        #     same-object matches on pose/lighting changes, causing ID
        #     switches despite the detector being correct.
        #   - max_age=45 (default 30): at reduced real-time FPS, 30 missed
        #     frames is a shorter real-world window than the tracker expects;
        #     raising it gives brief occlusions/misses more time to
        #     re-associate with the same ID instead of spawning a new one.
        #   - nn_budget=100 (default unbounded): caps how many past
        #     appearance vectors accumulate per track so matching stays fast
        #     and isn't diluted by very old, no-longer-representative samples.
        self._tracker = DeepSort(
            max_age=max_age,
            n_init=n_init,
            max_cosine_distance=max_cosine_distance,
            nn_budget=nn_budget,
            embedder=embedder,
            embedder_gpu=embedder_gpu,
            bgr=True,
            half=False,
        )

    @staticmethod
    def _to_ltwh(bbox_xyxy: tuple[float, float, float, float]) -> list[float]:
        x1, y1, x2, y2 = bbox_xyxy
        return [x1, y1, x2 - x1, y2 - y1]

    def update(self, detections: Sequence[Detection], frame: np.ndarray) -> List[Track]:
        raw = [
            (self._to_ltwh(det.bbox_xyxy), det.confidence, det.class_name)
            for det in detections
        ]
        raw_tracks = self._tracker.update_tracks(raw, frame=frame)

        tracks: List[Track] = []
        for t in raw_tracks:
            if not t.is_confirmed():
                continue
            left, top, right, bottom = t.to_ltrb()
            cx, cy = (left + right) / 2.0, (top + bottom) / 2.0
            try:
                track_id = int(t.track_id)
            except (TypeError, ValueError):
                track_id = abs(hash(t.track_id)) % 1_000_000

            class_name = t.get_det_class() or "object"
            confidence = t.get_det_conf()
            tracks.append(
                Track(
                    track_id=track_id,
                    class_name=class_name,
                    confidence=float(confidence) if confidence is not None else 0.0,
                    bbox_xyxy=(float(left), float(top), float(right), float(bottom)),
                    centroid=(float(cx), float(cy)),
                )
            )
        return tracks
