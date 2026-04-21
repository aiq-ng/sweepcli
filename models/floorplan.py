"""
Data models for representing floorplan objects and annotations.

FloorPlanObject stores the name and relative position of an object on
the room floorplan. Coordinates are normalised floats in the range
[0, 1] representing x and y positions relative to the floorplan
image's width and height respectively. Additional notes can be
recorded to provide context about the object (e.g. "ceiling smoke
detector", "desk power strip").
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, validator


class FloorPlanObject(BaseModel):
    """Represents an annotated object on the floorplan.

    Attributes
    ----------
    id:
        Unique identifier for this object within the case. Generated
        automatically.
    name:
        Human‑friendly name of the object (e.g. "desk", "smoke detector").
    x:
        Normalised x coordinate (0 ≤ x ≤ 1) relative to the width of
        the floorplan image.
    y:
        Normalised y coordinate (0 ≤ y ≤ 1) relative to the height of
        the floorplan image.
    note:
        Optional descriptive note about the object.
    created_at:
        Timestamp when the annotation was created.
    """

    id: str = Field(default_factory=lambda: datetime.utcnow().strftime("obj-%Y%m%d%H%M%S%f"))
    name: str
    x: float
    y: float
    note: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    @validator("x", "y")
    def check_range(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("Coordinate must be between 0 and 1")
        return v