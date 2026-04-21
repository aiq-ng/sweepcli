"""
Models for suspicious findings discovered during analyses.

Findings represent frequencies or signals that warrant further
investigation. They capture both the technical details (frequency,
score, metadata) and contextual information (nearby objects, notes).
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class Finding(BaseModel):
    """Represents a suspicious RF finding.

    Attributes
    ----------
    id:
        A unique identifier for this finding within its case. Generated
        automatically when the finding is created.
    freq:
        The centre frequency in MHz of the suspicious signal.
    score:
        A heuristic score from 0 to 100 indicating the level of
        suspicion. Higher means more suspicious. The scoring is based
        on simple rules (e.g. absence in baseline, strength, bursts).
    description:
        Free‑text description of why this finding was flagged.
    near_object:
        Optional name of the object (from the floorplan) near which
        the signal was strongest.
    timestamp:
        When the finding was created. Defaults to now.
    present_in_baseline:
        Whether this frequency also appeared in baseline scans. If
        true, the anomaly may be less concerning.
    """

    id: str = Field(default_factory=lambda: datetime.utcnow().strftime("%Y%m%d%H%M%S%f"))
    freq: float
    score: float
    description: str
    near_object: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    present_in_baseline: bool = False

    class Config:
        arbitrary_types_allowed = True