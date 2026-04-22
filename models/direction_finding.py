"""
Models for manual direction-finding workflows.

These models capture a structured record of operator-led null/body-
shield hunting after a suspicious target frequency has been identified.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


SignalIndication = Literal["stronger", "weaker", "null", "intermittent", "unchanged"]
SessionStatus = Literal["active", "concluded"]


class DirectionFindingObservation(BaseModel):
    """One operator observation during a DF session."""

    id: str = Field(default_factory=lambda: datetime.utcnow().strftime("dfobs-%Y%m%d%H%M%S%f"))
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    location_label: str
    orientation_note: str
    signal_indication: SignalIndication
    confidence: int = Field(ge=1, le=5)
    note: Optional[str] = None
    floorplan_object_id: Optional[str] = None


class DirectionFindingAssessment(BaseModel):
    """The final operator conclusion for a DF session."""

    id: str = Field(default_factory=lambda: datetime.utcnow().strftime("dfas-%Y%m%d%H%M%S%f"))
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    probable_source: str
    confidence: int = Field(ge=1, le=5)
    summary: Optional[str] = None
    floorplan_object_id: Optional[str] = None


class DirectionFindingSession(BaseModel):
    """A DF session linked to a target frequency or ranked target."""

    id: str = Field(default_factory=lambda: datetime.utcnow().strftime("df-%Y%m%d%H%M%S%f"))
    frequency_mhz: float
    radio: str
    span_mhz: float
    duration_seconds: int
    target_id: Optional[str] = None
    target_score: Optional[float] = None
    status: SessionStatus = "active"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    observations: List[DirectionFindingObservation] = Field(default_factory=list)
    assessment: Optional[DirectionFindingAssessment] = None

    def add_observation(self, observation: DirectionFindingObservation) -> None:
        """Append one DF observation to the session."""
        self.observations.append(observation)

    def conclude(self, assessment: DirectionFindingAssessment) -> None:
        """Mark the session concluded with a final assessment."""
        self.assessment = assessment
        self.status = "concluded"
