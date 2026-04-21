"""
Analysis modules for sweepcli.

These functions examine scan data and generate findings. The focus is
on rule‑based comparisons rather than machine learning; the goal is
transparency and predictability in the results.
"""

from .power_compare import compare_scans
from .wideband_priority import (
    DEFAULT_BASELINE_MATCH_TOLERANCE_MHZ,
    DEFAULT_DELTA_THRESHOLD_DB,
    DEFAULT_PEAK_MERGE_TOLERANCE_MHZ,
    DEFAULT_PEAK_PROMINENCE_DB,
    DEFAULT_RECOMMENDED_INSPECT_SPAN_MHZ,
    DEFAULT_TARGET_LIMIT,
    build_target_set,
    deduplicate_peaks,
    extract_peaks,
    plan_chunk_ranges,
    rank_targets_against_baseline,
    run_wideband_campaign,
)

__all__ = [
    "compare_scans",
    "DEFAULT_BASELINE_MATCH_TOLERANCE_MHZ",
    "DEFAULT_DELTA_THRESHOLD_DB",
    "DEFAULT_PEAK_MERGE_TOLERANCE_MHZ",
    "DEFAULT_PEAK_PROMINENCE_DB",
    "DEFAULT_RECOMMENDED_INSPECT_SPAN_MHZ",
    "DEFAULT_TARGET_LIMIT",
    "plan_chunk_ranges",
    "extract_peaks",
    "deduplicate_peaks",
    "run_wideband_campaign",
    "rank_targets_against_baseline",
    "build_target_set",
]
