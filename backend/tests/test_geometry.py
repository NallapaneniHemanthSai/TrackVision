from app.pipeline.geometry import (
    denormalize,
    line_intersection,
    normalize,
    point_in_polygon,
    polygon_bounds,
    segment_side,
    segments_intersect,
)


def test_denormalize_and_normalize_roundtrip():
    assert denormalize((0.5, 0.25), 640, 480) == (320.0, 120.0)
    assert normalize((320.0, 120.0), 640, 480) == (0.5, 0.25)
    assert normalize((10.0, 10.0), 0, 0) == (0.0, 0.0)  # guards zero-size frame


def test_segment_side_left_right_on():
    a, b = (0.0, 0.0), (10.0, 0.0)  # left-to-right horizontal line
    assert segment_side((5.0, 5.0), a, b) == 1   # below (screen y grows down)
    assert segment_side((5.0, -5.0), a, b) == -1  # above
    assert segment_side((5.0, 0.0), a, b) == 0    # on the line


def test_segments_intersect_crossing_and_disjoint():
    assert segments_intersect((0.0, 0.0), (10.0, 10.0), (0.0, 10.0), (10.0, 0.0)) is True
    assert segments_intersect((0.0, 0.0), (1.0, 1.0), (2.0, 2.0), (3.0, 3.0)) is False
    # touching at an endpoint counts as intersecting
    assert segments_intersect((0.0, 0.0), (5.0, 0.0), (5.0, 0.0), (5.0, 5.0)) is True


def test_line_intersection_point_and_parallel():
    pt = line_intersection((0.0, 0.0), (10.0, 0.0), (5.0, -5.0), (5.0, 5.0))
    assert pt == (5.0, 0.0)
    assert line_intersection((0.0, 0.0), (10.0, 0.0), (0.0, 1.0), (10.0, 1.0)) is None


def test_point_in_polygon():
    square = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]
    assert point_in_polygon((5.0, 5.0), square) is True
    assert point_in_polygon((15.0, 5.0), square) is False
    assert point_in_polygon((-1.0, -1.0), square) is False


def test_polygon_bounds():
    poly = [(2.0, 3.0), (8.0, 1.0), (5.0, 9.0)]
    assert polygon_bounds(poly) == (2.0, 1.0, 8.0, 9.0)


def test_segment_side_matches_cross_product_sign():
    # Directed line a->b going down-right; (10,0) is left of it, (0,10) is right.
    a, b = (0.0, 0.0), (10.0, 10.0)
    assert segment_side((10.0, 0.0), a, b) == -1
    assert segment_side((0.0, 10.0), a, b) == 1
