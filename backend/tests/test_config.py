"""Guards against configuration drift between the three places defaults live:
the canonical constants (app/defaults.py), the process Settings (app/config.py),
and the PipelineConfig wire model (app/schemas/stream.py). If any of these fall
out of sync again, one of these assertions fails.
"""
from app.api.routes_config import get_default_config
from app.config import settings
from app.defaults import (
    DEFAULT_CLASSES,
    DEFAULT_CONFIDENCE,
    DEFAULT_DETECTION_SCALE,
    DEFAULT_IOU,
    DEFAULT_JPEG_QUALITY,
    DEFAULT_LINE_Y_FRACTION,
    DEFAULT_MAX_FPS,
    DEFAULT_TRACKER_NAME,
)
from app.schemas.stream import PipelineConfig


def test_pipeline_config_defaults_match_canonical():
    c = PipelineConfig()
    assert c.confidence == DEFAULT_CONFIDENCE
    assert c.iou == DEFAULT_IOU
    assert c.classes == DEFAULT_CLASSES
    assert c.line_y_fraction == DEFAULT_LINE_Y_FRACTION
    assert c.max_fps == DEFAULT_MAX_FPS
    assert c.jpeg_quality == DEFAULT_JPEG_QUALITY
    assert c.detection_scale == DEFAULT_DETECTION_SCALE


def test_settings_defaults_match_canonical():
    assert settings.default_confidence == DEFAULT_CONFIDENCE
    assert settings.default_iou == DEFAULT_IOU
    assert settings.default_classes == DEFAULT_CLASSES
    assert settings.default_line_y_fraction == DEFAULT_LINE_Y_FRACTION
    assert settings.default_max_fps == DEFAULT_MAX_FPS
    assert settings.tracker_name == DEFAULT_TRACKER_NAME


def test_get_default_config_matches_canonical():
    c = get_default_config()
    assert c.confidence == DEFAULT_CONFIDENCE
    assert c.iou == DEFAULT_IOU
    assert c.classes == DEFAULT_CLASSES
    assert c.line_y_fraction == DEFAULT_LINE_Y_FRACTION
    assert c.max_fps == DEFAULT_MAX_FPS


def test_pipeline_config_classes_default_is_isolated():
    # default_factory must hand each instance its own list, so mutating one
    # config's classes can't leak into the shared canonical default.
    a = PipelineConfig()
    a.classes.append("boat")
    b = PipelineConfig()
    assert "boat" not in b.classes
    assert DEFAULT_CLASSES == ["person", "bicycle", "car", "motorcycle", "bus", "truck"]
