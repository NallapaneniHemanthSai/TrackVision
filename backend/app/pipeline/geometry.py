"""Pure 2D geometry helpers shared by the tracking analytics and (from Phase 3)
the zone-based alert rules.

Annotations are stored in normalized [0, 1] coordinates so they are independent
of frame resolution; callers `denormalize` to pixel space for a given frame and
then use the segment / polygon predicates below. Everything here is pure and
unit-testable.
"""
from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

Point = Tuple[float, float]

_EPS = 1e-9


def denormalize(point: Point, width: float, height: float) -> Point:
    """Map a normalized (0-1) point to pixel coordinates for a WxH frame."""
    return (point[0] * width, point[1] * height)


def normalize(point: Point, width: float, height: float) -> Point:
    """Inverse of :func:`denormalize` (guards against zero-sized frames)."""
    return (point[0] / width if width else 0.0, point[1] / height if height else 0.0)


def _orientation(a: Point, b: Point, c: Point) -> int:
    """Sign of the cross product (b-a) x (c-a): +1 CCW, -1 CW, 0 collinear."""
    val = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if val > _EPS:
        return 1
    if val < -_EPS:
        return -1
    return 0


def segment_side(point: Point, a: Point, b: Point) -> int:
    """Which side of the directed line a->b the point is on: +1 right, -1 left,
    0 on the line. (Screen coords: y grows downward, so +1 is 'below' a
    left-to-right line.)"""
    return _orientation(a, b, point)


def _on_segment(a: Point, b: Point, c: Point) -> bool:
    """Assuming c is collinear with a-b, is c within the a-b bounding box?"""
    return min(a[0], b[0]) - _EPS <= c[0] <= max(a[0], b[0]) + _EPS and (
        min(a[1], b[1]) - _EPS <= c[1] <= max(a[1], b[1]) + _EPS
    )


def segments_intersect(p1: Point, p2: Point, p3: Point, p4: Point) -> bool:
    """True if segment p1-p2 intersects segment p3-p4 (including touching)."""
    o1 = _orientation(p1, p2, p3)
    o2 = _orientation(p1, p2, p4)
    o3 = _orientation(p3, p4, p1)
    o4 = _orientation(p3, p4, p2)
    if o1 != o2 and o3 != o4:
        return True
    if o1 == 0 and _on_segment(p1, p2, p3):
        return True
    if o2 == 0 and _on_segment(p1, p2, p4):
        return True
    if o3 == 0 and _on_segment(p3, p4, p1):
        return True
    if o4 == 0 and _on_segment(p3, p4, p2):
        return True
    return False


def line_intersection(a: Point, b: Point, c: Point, d: Point) -> Optional[Point]:
    """Intersection point of the two infinite lines a-b and c-d, or None if
    they are parallel."""
    rx, ry = b[0] - a[0], b[1] - a[1]
    sx, sy = d[0] - c[0], d[1] - c[1]
    denom = rx * sy - ry * sx
    if abs(denom) < _EPS:
        return None
    t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / denom
    return (a[0] + t * rx, a[1] + t * ry)


def point_in_polygon(point: Point, polygon: Sequence[Point]) -> bool:
    """Even-odd ray-casting test. Polygon is an ordered list of vertices."""
    x, y = point
    inside = False
    n = len(polygon)
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def polygon_bounds(polygon: Sequence[Point]) -> Tuple[float, float, float, float]:
    """Axis-aligned bounding box (min_x, min_y, max_x, max_y) of a polygon."""
    xs: List[float] = [p[0] for p in polygon]
    ys: List[float] = [p[1] for p in polygon]
    return (min(xs), min(ys), max(xs), max(ys))
