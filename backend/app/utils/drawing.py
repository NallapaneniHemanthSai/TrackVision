"""OpenCV drawing helpers for annotating frames with tracks, trails and the
line-crossing counter overlay."""
from __future__ import annotations

from typing import List, Optional, Sequence

import cv2
import numpy as np

_PALETTE = [
    (66, 133, 244),
    (219, 68, 55),
    (244, 180, 0),
    (15, 157, 88),
    (171, 71, 188),
    (0, 172, 193),
    (255, 112, 67),
    (158, 157, 36),
]


def color_for_id(track_id: int) -> tuple[int, int, int]:
    return _PALETTE[track_id % len(_PALETTE)]


def draw_track(
    frame: np.ndarray,
    bbox_xyxy: Sequence[float],
    track_id: int,
    class_name: str,
    confidence: float,
    speed_px_s: float,
    trail: List[List[float]],
) -> None:
    color = color_for_id(track_id)
    x1, y1, x2, y2 = (int(v) for v in bbox_xyxy)
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

    label = f"#{track_id} {class_name} {confidence:.2f} {speed_px_s:.0f}px/s"
    (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
    cv2.rectangle(frame, (x1, max(0, y1 - th - 8)), (x1 + tw + 6, y1), color, -1)
    cv2.putText(frame, label, (x1 + 3, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)

    for i in range(1, len(trail)):
        p1 = (int(trail[i - 1][0]), int(trail[i - 1][1]))
        p2 = (int(trail[i][0]), int(trail[i][1]))
        cv2.line(frame, p1, p2, color, 2)


def draw_line_counter(frame: np.ndarray, line_y_fraction: float, line_in: int, line_out: int) -> None:
    h, w = frame.shape[:2]
    y = int(h * line_y_fraction)
    cv2.line(frame, (0, y), (w, y), (0, 255, 255), 1)
    cv2.putText(
        frame,
        f"IN: {line_in}  OUT: {line_out}",
        (10, max(20, y - 10)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (0, 255, 255),
        1,
        cv2.LINE_AA,
    )


def draw_hud(frame: np.ndarray, fps: float, frame_id: int, camera_label: Optional[str] = None) -> None:
    h, _ = frame.shape[:2]
    text = f"FPS: {fps:.1f}  Frame: {frame_id}"
    if camera_label:
        text += f"  {camera_label}"
    cv2.putText(frame, text, (10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
