"""
Pydantic models for representing a sweep case and related items.

The Case model encapsulates all information about a sweep session for a
particular room. It holds metadata such as operator, date and
location along with collections of scans, objects and findings. The
ScanResult model captures information about each individual sweep
recording (baseline, quick, inspect, etc.).
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from .direction_finding import DirectionFindingSession
from .finding import Finding
from .floorplan import FloorPlanObject
from .priority import TargetSet, WidebandCampaign


class ScanResult(BaseModel):
    """Represents the result of an RF sweep operation.

    Attributes
    ----------
    id:
        Unique identifier for this scan result.
    scan_type:
        Type of scan (e.g. "baseline", "quick", "inspect").
    radio:
        Identifier of the radio used to capture this scan (e.g. "rtlsdr",
        "hackrf", "bladerf").
    freq_start:
        Starting frequency in MHz, or None for unknown/automatic ranges.
    freq_end:
        End frequency in MHz, or None when unspecified.
    timestamp:
        When the scan was performed.
    data_path:
        Path to the raw data file produced by the scan.
    description:
        Optional free‑form description.
    """

    id: str = Field(default_factory=lambda: datetime.utcnow().strftime("scan-%Y%m%d%H%M%S%f"))
    scan_type: str
    radio: str
    freq_start: Optional[float] = None
    freq_end: Optional[float] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    data_path: str
    description: Optional[str] = None


class Case(BaseModel):
    """Represents a full sweep case.

    A case is created via the ``sweep init`` command and persists
    across multiple sweeps. It contains metadata about the room and
    operator, lists of scans (baseline and other), floorplan objects,
    arbitrary notes and suspicious findings.
    """

    name: str
    room_name: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    operator: Optional[str] = None
    floorplan_path: Optional[str] = None
    objects: List[FloorPlanObject] = Field(default_factory=list)
    baseline_scans: List[ScanResult] = Field(default_factory=list)
    scans: List[ScanResult] = Field(default_factory=list)
    wideband_baselines: List[WidebandCampaign] = Field(default_factory=list)
    wideband_scans: List[WidebandCampaign] = Field(default_factory=list)
    target_sets: List[TargetSet] = Field(default_factory=list)
    df_sessions: List[DirectionFindingSession] = Field(default_factory=list)
    findings: List[Finding] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)

    class Config:
        arbitrary_types_allowed = True

    # Convenience methods to append items and ensure persistence.
    def add_scan(self, scan: ScanResult, baseline: bool = False) -> None:
        """Add a scan result to the case.

        Parameters
        ----------
        scan:
            The scan result to append.
        baseline:
            If true, the scan is added to the baseline scans list
            instead of the regular scans list.
        """
        if baseline:
            self.baseline_scans.append(scan)
        else:
            self.scans.append(scan)

    def add_wideband_campaign(
        self, campaign: WidebandCampaign, baseline: bool = False
    ) -> None:
        """Store a wideband scan campaign on the case."""
        if baseline:
            self.wideband_baselines.append(campaign)
        else:
            self.wideband_scans.append(campaign)

    def add_object(self, obj: FloorPlanObject) -> None:
        """Add a floorplan object annotation to the case."""
        self.objects.append(obj)

    def add_finding(self, finding: Finding) -> None:
        """Add a finding to the case."""
        self.findings.append(finding)

    def add_note(self, note: str) -> None:
        """Add a free‑form note to the case."""
        self.notes.append(note)

    def add_target_set(self, target_set: TargetSet) -> None:
        """Store a generated follow-up target set on the case."""
        self.target_sets.append(target_set)

    def add_df_session(self, session: DirectionFindingSession) -> None:
        """Store a direction-finding session on the case."""
        self.df_sessions.append(session)
