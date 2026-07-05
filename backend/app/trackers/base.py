"""Tracker abstraction so the tracking algorithm can be swapped via config.

Only DeepSORT is implemented today. ByteTrack/BoT-SORT (mentioned in the
product spec as configurable alternatives) can be added later by writing a
class that satisfies `Tracker` and registering it in `get_tracker` — no
changes needed anywhere else in the pipeline.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Protocol, Sequence

import numpy as np

from app.detectors.yolo_detector import Detection


@dataclass
class Track:
    track_id: int
    class_name: str
    confidence: float
    bbox_xyxy: tuple[float, float, float, float]
    centroid: tuple[float, float]


class Tracker(Protocol):
    def update(self, detections: Sequence[Detection], frame: np.ndarray) -> List[Track]:
        ...


def get_tracker(name: str) -> Tracker:
    if name == "deepsort":
        from app.trackers.deepsort_tracker import DeepSortTracker

        return DeepSortTracker()
    raise ValueError(f"Unknown tracker '{name}'. Available: ['deepsort']")
