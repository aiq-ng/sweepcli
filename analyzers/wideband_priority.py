"""
Wideband priority-analysis utilities.

This module implements chunk planning, peak extraction, wideband
campaign execution, and ranking of follow-up targets against a stored
baseline campaign.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd

from sweepcli.models import (
    ChunkScan,
    FollowUpTarget,
    PeakRecord,
    TargetSet,
    WidebandCampaign,
)
from sweepcli.storage import save_artifact

DEFAULT_PEAK_PROMINENCE_DB = 8.0
DEFAULT_PEAK_WINDOW_BINS = 3
DEFAULT_PEAK_MERGE_TOLERANCE_MHZ = 0.15
DEFAULT_BASELINE_MATCH_TOLERANCE_MHZ = 0.2
DEFAULT_DELTA_THRESHOLD_DB = 4.0
DEFAULT_RECOMMENDED_INSPECT_SPAN_MHZ = 1.0
DEFAULT_TARGET_LIMIT = 20


@dataclass(frozen=True)
class RadioProfile:
    """Radio-specific scanning defaults."""

    chunk_span_mhz: float
    chunk_overlap_mhz: float
    presets: Dict[str, Tuple[float, float]]


def plan_chunk_ranges(
    freq_start: float,
    freq_end: float,
    chunk_span_mhz: float,
    overlap_mhz: float,
) -> List[Tuple[float, float]]:
    """Split a frequency span into deterministic overlapping chunks."""
    if freq_end <= freq_start:
        raise ValueError("freq_end must be greater than freq_start")
    if chunk_span_mhz <= 0:
        raise ValueError("chunk_span_mhz must be positive")
    if overlap_mhz < 0 or overlap_mhz >= chunk_span_mhz:
        raise ValueError("overlap_mhz must be >= 0 and smaller than chunk_span_mhz")

    ranges: List[Tuple[float, float]] = []
    step = chunk_span_mhz - overlap_mhz
    current_start = freq_start
    while current_start < freq_end:
        current_end = min(current_start + chunk_span_mhz, freq_end)
        ranges.append((round(current_start, 6), round(current_end, 6)))
        if current_end >= freq_end:
            break
        current_start += step
    return ranges


def extract_peaks(
    df: pd.DataFrame,
    chunk_id: str,
    prominence_db: float = DEFAULT_PEAK_PROMINENCE_DB,
    window_bins: int = DEFAULT_PEAK_WINDOW_BINS,
    merge_tolerance_mhz: float = DEFAULT_PEAK_MERGE_TOLERANCE_MHZ,
) -> List[PeakRecord]:
    """Extract prominent local peaks from a power spectrum."""
    if df.empty:
        return []

    sorted_df = df.sort_values("frequency_mhz").reset_index(drop=True)
    freqs = sorted_df["frequency_mhz"].to_numpy()
    powers = sorted_df["power_db"].to_numpy()
    peaks: List[PeakRecord] = []

    for idx in range(1, len(sorted_df) - 1):
        left = max(0, idx - window_bins)
        right = min(len(sorted_df), idx + window_bins + 1)
        neighborhood = powers[left:right]
        local_floor = float(np.median(np.delete(neighborhood, idx - left)))
        current_power = float(powers[idx])
        if current_power < float(powers[idx - 1]) or current_power <= float(powers[idx + 1]):
            continue
        prominence = current_power - local_floor
        if prominence < prominence_db:
            continue
        peaks.append(
            PeakRecord(
                frequency_mhz=float(freqs[idx]),
                power_db=current_power,
                noise_floor_db=local_floor,
                prominence_db=float(prominence),
                chunk_id=chunk_id,
            )
        )

    return deduplicate_peaks(peaks, merge_tolerance_mhz)


def deduplicate_peaks(
    peaks: Iterable[PeakRecord],
    tolerance_mhz: float = DEFAULT_PEAK_MERGE_TOLERANCE_MHZ,
) -> List[PeakRecord]:
    """Merge peaks that represent the same signal across adjacent bins/chunks."""
    sorted_peaks = sorted(peaks, key=lambda peak: peak.frequency_mhz)
    merged: List[PeakRecord] = []
    for peak in sorted_peaks:
        if not merged:
            merged.append(peak)
            continue
        previous = merged[-1]
        if peak.frequency_mhz - previous.frequency_mhz <= tolerance_mhz:
            if peak.power_db > previous.power_db:
                merged[-1] = peak
            continue
        merged.append(peak)
    return merged


def save_peak_summary(
    case_name: str, radio: str, scan_type: str, peaks: List[PeakRecord]
) -> Path:
    """Persist peak metadata as a CSV artifact."""
    frame = pd.DataFrame(
        [
            {
                "peak_id": peak.id,
                "frequency_mhz": peak.frequency_mhz,
                "power_db": peak.power_db,
                "noise_floor_db": peak.noise_floor_db,
                "prominence_db": peak.prominence_db,
                "chunk_id": peak.chunk_id,
            }
            for peak in peaks
        ]
    )
    csv_bytes = frame.to_csv(index=False).encode("utf-8")
    return save_artifact(case_name, f"{scan_type}_{radio}_peaks.csv", csv_bytes)


def save_target_summary(case_name: str, target_set: TargetSet) -> Path:
    """Persist ranked target metadata as a CSV artifact."""
    frame = pd.DataFrame(
        [
            {
                "target_id": target.id,
                "frequency_mhz": target.frequency_mhz,
                "score": target.score,
                "reason": target.reason,
                "observed_power_db": target.observed_power_db,
                "baseline_power_db": target.baseline_power_db,
                "delta_power_db": target.delta_power_db,
                "present_in_baseline": target.present_in_baseline,
                "recommended_inspect_span_mhz": target.recommended_inspect_span_mhz,
                "source_peak_id": target.source_peak_id,
                "baseline_peak_id": target.baseline_peak_id,
            }
            for target in target_set.targets
        ]
    )
    csv_bytes = frame.to_csv(index=False).encode("utf-8")
    return save_artifact(case_name, f"{target_set.id}_targets.csv", csv_bytes)


def run_wideband_campaign(
    *,
    case_name: str,
    radio,
    radio_name: str,
    scan_type: str,
    freq_start: float,
    freq_end: float,
    duration_seconds: int,
    chunk_span_mhz: float,
    overlap_mhz: float,
    preset: Optional[str] = None,
) -> Tuple[WidebandCampaign, pd.DataFrame]:
    """Execute a chunked scan campaign and return its persisted metadata."""
    chunk_ranges = plan_chunk_ranges(freq_start, freq_end, chunk_span_mhz, overlap_mhz)
    combined_frames: List[pd.DataFrame] = []
    chunks: List[ChunkScan] = []
    peaks: List[PeakRecord] = []

    for chunk_start, chunk_end in chunk_ranges:
        chunk_path, chunk_df = radio.scan_range(chunk_start, chunk_end, duration_seconds)
        chunk = ChunkScan(freq_start=chunk_start, freq_end=chunk_end, data_path=str(chunk_path))
        chunks.append(chunk)
        annotated_df = chunk_df.copy()
        annotated_df["chunk_id"] = chunk.id
        combined_frames.append(annotated_df)
        peaks.extend(extract_peaks(chunk_df, chunk.id))

    combined_df = pd.concat(combined_frames, ignore_index=True).sort_values("frequency_mhz")
    combined_csv = combined_df[["frequency_mhz", "power_db", "chunk_id"]].to_csv(index=False).encode("utf-8")
    combined_path = save_artifact(case_name, f"{scan_type}_{radio_name}_combined.csv", combined_csv)
    deduped_peaks = deduplicate_peaks(peaks, DEFAULT_PEAK_MERGE_TOLERANCE_MHZ)
    peak_summary_path = save_peak_summary(case_name, radio_name, scan_type, deduped_peaks)

    return (
        WidebandCampaign(
            scan_type=scan_type,
            radio=radio_name,
            freq_start=freq_start,
            freq_end=freq_end,
            preset=preset,
            duration_seconds=duration_seconds,
            combined_data_path=str(combined_path),
            peak_summary_path=str(peak_summary_path),
            chunks=chunks,
            peaks=deduped_peaks,
        ),
        combined_df,
    )


def rank_targets_against_baseline(
    baseline_campaign: WidebandCampaign,
    source_campaign: WidebandCampaign,
    min_score: float = 0.0,
    max_targets: int = DEFAULT_TARGET_LIMIT,
    match_tolerance_mhz: float = DEFAULT_BASELINE_MATCH_TOLERANCE_MHZ,
    min_delta_db: float = DEFAULT_DELTA_THRESHOLD_DB,
) -> List[FollowUpTarget]:
    """Generate ranked follow-up targets from a source campaign."""
    baseline_peaks = sorted(baseline_campaign.peaks, key=lambda peak: peak.frequency_mhz)
    targets: List[FollowUpTarget] = []

    for source_peak in sorted(source_campaign.peaks, key=lambda peak: peak.frequency_mhz):
        baseline_peak = _nearest_peak(
            baseline_peaks, source_peak.frequency_mhz, match_tolerance_mhz
        )
        if baseline_peak is None:
            score = min(
                100.0,
                80.0
                + max(0.0, source_peak.prominence_db) * 1.5
                + max(0.0, source_peak.power_db + 100.0) * 0.25,
            )
            reason = (
                f"New peak at {source_peak.frequency_mhz:.3f} MHz absent from baseline; "
                f"power {source_peak.power_db:.1f} dB."
            )
            target = FollowUpTarget(
                frequency_mhz=source_peak.frequency_mhz,
                score=round(score, 2),
                reason=reason,
                observed_power_db=source_peak.power_db,
                present_in_baseline=False,
                recommended_inspect_span_mhz=DEFAULT_RECOMMENDED_INSPECT_SPAN_MHZ,
                source_peak_id=source_peak.id,
            )
        else:
            delta = source_peak.power_db - baseline_peak.power_db
            if delta < min_delta_db:
                continue
            score = min(
                99.0,
                60.0
                + delta * 5.0
                + max(0.0, source_peak.prominence_db) * 1.2
                + max(0.0, source_peak.power_db + 100.0) * 0.15,
            )
            reason = (
                f"Baseline-matched peak at {source_peak.frequency_mhz:.3f} MHz rose by "
                f"{delta:.1f} dB over baseline."
            )
            target = FollowUpTarget(
                frequency_mhz=source_peak.frequency_mhz,
                score=round(score, 2),
                reason=reason,
                observed_power_db=source_peak.power_db,
                baseline_power_db=baseline_peak.power_db,
                delta_power_db=round(delta, 2),
                present_in_baseline=True,
                recommended_inspect_span_mhz=DEFAULT_RECOMMENDED_INSPECT_SPAN_MHZ,
                source_peak_id=source_peak.id,
                baseline_peak_id=baseline_peak.id,
            )
        if target.score >= min_score:
            targets.append(target)

    targets.sort(
        key=lambda target: (
            0 if not target.present_in_baseline else 1,
            -target.score,
            -(target.delta_power_db or 0.0),
            -target.observed_power_db,
        )
    )
    return targets[:max_targets]


def build_target_set(
    case_name: str,
    baseline_campaign: WidebandCampaign,
    source_campaign: WidebandCampaign,
    min_score: float = 0.0,
    max_targets: int = DEFAULT_TARGET_LIMIT,
) -> TargetSet:
    """Build and persist a target set from two campaigns."""
    targets = rank_targets_against_baseline(
        baseline_campaign,
        source_campaign,
        min_score=min_score,
        max_targets=max_targets,
    )
    target_set = TargetSet(
        baseline_campaign_id=baseline_campaign.id,
        source_campaign_id=source_campaign.id,
        target_summary_path="",
        min_score=min_score,
        max_targets=max_targets,
        targets=targets,
    )
    summary_path = save_target_summary(case_name, target_set)
    target_set.target_summary_path = str(summary_path)
    return target_set


def _nearest_peak(
    peaks: List[PeakRecord],
    frequency_mhz: float,
    tolerance_mhz: float,
) -> Optional[PeakRecord]:
    """Find the nearest baseline peak within tolerance."""
    if not peaks:
        return None
    best_peak: Optional[PeakRecord] = None
    best_distance = None
    for peak in peaks:
        distance = abs(peak.frequency_mhz - frequency_mhz)
        if distance > tolerance_mhz:
            continue
        if best_distance is None or distance < best_distance:
            best_peak = peak
            best_distance = distance
    return best_peak
