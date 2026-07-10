"""Generic annotation domain model shared by the counting line and (from
Phase 3) polygon zones.

An annotation is a named, coloured shape stored in normalized [0, 1]
coordinates so it is independent of frame resolution. Today the UI only edits
the counting line, but polygons are part of the model now so the alert engine
can reuse them without a rewrite.
"""
from __future__ import annotations

from typing import Dict, List, Literal, Tuple

from pydantic import BaseModel, Field, model_validator

AnnotationType = Literal["line", "polygon"]


class NormPoint(BaseModel):
    """A point in normalized [0, 1] frame coordinates."""

    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)

    def as_tuple(self) -> Tuple[float, float]:
        return (self.x, self.y)


class Annotation(BaseModel):
    id: str = Field(min_length=1)
    type: AnnotationType
    name: str = ""
    color: str = "#22d3ee"
    visible: bool = True
    points: List[NormPoint]
    metadata: Dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate_geometry(self) -> "Annotation":
        if self.type == "line" and len(self.points) != 2:
            raise ValueError("a 'line' annotation must have exactly 2 points")
        if self.type == "polygon" and len(self.points) < 3:
            raise ValueError("a 'polygon' annotation must have at least 3 points")
        return self

    def as_tuples(self) -> List[Tuple[float, float]]:
        return [p.as_tuple() for p in self.points]


def ensure_unique_ids(annotations: List[Annotation]) -> None:
    """Raise ValueError if any two annotations share an id."""
    ids = [a.id for a in annotations]
    if len(ids) != len(set(ids)):
        raise ValueError("annotation ids must be unique")
