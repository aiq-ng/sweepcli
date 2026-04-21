"""
Models for wideband priority analysis.

These models capture chunked wideband scan campaigns, extracted peaks,
and ranked follow-up targets for direction-finding workflows.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class ChunkScan(BaseModel):
    """Metadata for one chunk within a wideband scan campaign."""

    id: str = Field(default_factory=lambda: datetime.utcnow().strftime("chunk-%Y%m%d%H%M%S%f"))
    freq_start: float
    freq_end: float
    data_path: str


class PeakRecord(BaseModel):
    """A detected peak within a wideband campaign."""

    id: str = Field(default_factory=lambda: datetime.utcnow().strftime("peak-%Y%m%d%H%M%S%f"))
    frequency_mhz: float
    power_db: float
    noise_floor_db: float
    prominence_db: float
    chunk_id: str


class WidebandCampaign(BaseModel):
    """Represents a chunked baseline or comparison scan campaign."""

    id: str = Field(default_factory=lambda: datetime.utcnow().strftime("campaign-%Y%m%d%H%M%S%f"))
    scan_type: str
    radio: str
    freq_start: float
    freq_end: float
    preset: Optional[str] = None
    duration_seconds: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    combined_data_path: str
    peak_summary_path: str
    chunks: List[ChunkScan] = Field(default_factory=list)
    peaks: List[PeakRecord] = Field(default_factory=list)


class FollowUpTarget(BaseModel):
    """A ranked frequency that should be revisited with inspect/DF gear."""

    id: str = Field(default_factory=lambda: datetime.utcnow().strftime("target-%Y%m%d%H%M%S%f"))
    frequency_mhz: float
    score: float
    reason: str
    observed_power_db: float
    baseline_power_db: Optional[float] = None
    delta_power_db: Optional[float] = None
    present_in_baseline: bool = False
    recommended_inspect_span_mhz: float = 1.0
    source_peak_id: str
    baseline_peak_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TargetSet(BaseModel):
    """A persisted set of follow-up targets generated from one comparison."""

    id: str = Field(default_factory=lambda: datetime.utcnow().strftime("targets-%Y%m%d%H%M%S%f"))
    baseline_campaign_id: str
    source_campaign_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    target_summary_path: str
    min_score: float
    max_targets: int
    targets: List[FollowUpTarget] = Field(default_factory=list)
