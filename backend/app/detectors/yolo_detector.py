"""YOLOv5 object detector, backed by Ultralytics' officially retrained yolov5*u weights.

Loading through the `ultralytics` package (rather than torch.hub) avoids a
runtime git dependency and gives us the same unified Results API used across
the YOLOv5/v8/v11 family, which keeps the door open for swapping model sizes
or generations later via config alone.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import List, Sequence

import numpy as np
from ultralytics import YOLO

logger = logging.getLogger("trackvision.detector")


@dataclass(frozen=True)
class Detection:
    bbox_xyxy: tuple[float, float, float, float]
    confidence: float
    class_name: str


class YoloDetector:
    def __init__(self, weights_path: Path, device: str = "cpu") -> None:
        self.weights_path = weights_path
        self.device = device
        logger.info("Loading YOLO weights from %s on device=%s", weights_path, device)
        self.model = YOLO(str(weights_path))
        try:
            self.model.to(device)
        except Exception:  # pragma: no cover - defensive, some devices reject .to()
            logger.warning("Could not move model to device=%s, falling back to cpu", device)
            self.device = "cpu"
        self._names: dict[int, str] = self.model.names

    def detect(
        self,
        frame: np.ndarray,
        confidence: float,
        iou: float,
        classes: Sequence[str] | None = None,
    ) -> List[Detection]:
        class_ids = None
        if classes:
            wanted = set(classes)
            class_ids = [idx for idx, name in self._names.items() if name in wanted]
            if not class_ids:
                return []

        results = self.model.predict(
            frame,
            conf=confidence,
            iou=iou,
            classes=class_ids,
            device=self.device,
            verbose=False,
        )

        detections: List[Detection] = []
        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
            for box in boxes:
                x1, y1, x2, y2 = (float(v) for v in box.xyxy[0].tolist())
                conf = float(box.conf[0].item())
                cls_id = int(box.cls[0].item())
                class_name = self._names.get(cls_id, str(cls_id))
                detections.append(Detection((x1, y1, x2, y2), conf, class_name))
        return detections
