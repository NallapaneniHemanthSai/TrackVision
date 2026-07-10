import pytest
from pydantic import ValidationError

from app.schemas.annotations import Annotation
from app.schemas.stream import PipelineConfig


def _line(id="l1", y=0.5):
    return {"id": id, "type": "line", "points": [{"x": 0.0, "y": y}, {"x": 1.0, "y": y}]}


def _polygon(id="z1"):
    return {"id": id, "type": "polygon", "points": [{"x": 0.1, "y": 0.1}, {"x": 0.4, "y": 0.1}, {"x": 0.4, "y": 0.4}]}


def test_line_annotation_valid_and_serializes():
    ann = Annotation.model_validate(_line())
    assert ann.type == "line"
    assert ann.as_tuples() == [(0.0, 0.5), (1.0, 0.5)]
    # round-trips through JSON
    assert Annotation.model_validate_json(ann.model_dump_json()) == ann


def test_polygon_annotation_valid():
    ann = Annotation.model_validate(_polygon())
    assert ann.type == "polygon"
    assert len(ann.points) == 3


def test_line_requires_exactly_two_points():
    with pytest.raises(ValidationError):
        Annotation.model_validate({"id": "l", "type": "line", "points": [{"x": 0.0, "y": 0.5}]})


def test_polygon_requires_three_points():
    two_points = [{"x": 0.0, "y": 0.0}, {"x": 0.1, "y": 0.1}]
    with pytest.raises(ValidationError):
        Annotation.model_validate({"id": "z", "type": "polygon", "points": two_points})


def test_points_must_be_normalized():
    with pytest.raises(ValidationError):
        Annotation.model_validate({"id": "l", "type": "line", "points": [{"x": 0.0, "y": 0.5}, {"x": 1.5, "y": 0.5}]})


def test_empty_id_rejected():
    with pytest.raises(ValidationError):
        Annotation.model_validate({"id": "", "type": "line", "points": [{"x": 0.0, "y": 0.5}, {"x": 1.0, "y": 0.5}]})


def test_config_accepts_counting_line_and_zones():
    cfg = PipelineConfig.model_validate({"counting_line": _line(), "zones": [_polygon()]})
    assert cfg.counting_line is not None
    assert len(cfg.zones) == 1


def test_config_rejects_non_line_counting_line():
    with pytest.raises(ValidationError):
        PipelineConfig.model_validate({"counting_line": _polygon()})


def test_config_rejects_non_polygon_zone():
    with pytest.raises(ValidationError):
        PipelineConfig.model_validate({"zones": [_line()]})


def test_config_rejects_duplicate_annotation_ids():
    with pytest.raises(ValidationError):
        PipelineConfig.model_validate({"counting_line": _line(id="dup"), "zones": [_polygon(id="dup")]})


def test_config_defaults_have_no_annotations():
    cfg = PipelineConfig()
    assert cfg.counting_line is None
    assert cfg.zones == []
