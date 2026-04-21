"""
Functions for comparing RF power spectra and generating findings.

The simplest form of analysis implemented here is a direct bin‑wise
comparison between a baseline scan and a subsequent scan. Bins where
the new power level exceeds the baseline by a configurable threshold
(default 6 dB) are flagged as suspicious. If a frequency appears in
the new scan but not in the baseline (because the baseline used a
different bin grid), it is also flagged.
"""

from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd

from sweepcli.models import Finding


def compare_scans(
    baseline_df: pd.DataFrame,
    new_df: pd.DataFrame,
    threshold_db: float = 6.0,
    max_findings: int = 20,
) -> List[Finding]:
    """Compare two power spectra and return suspicious findings.

    Parameters
    ----------
    baseline_df:
        DataFrame with columns ``frequency_mhz`` and ``power_db`` for
        the baseline scan.
    new_df:
        DataFrame with the same columns for the new scan.
    threshold_db:
        Minimum increase in dB above the baseline required to flag a
        frequency as suspicious.
    max_findings:
        Maximum number of findings to return. Excess findings will be
        dropped after sorting by score.

    Returns
    -------
    list of Finding
        A list of suspicious findings sorted by descending score.
    """
    # Ensure frequency columns are sorted for efficient join
    baseline_sorted = baseline_df.sort_values("frequency_mhz")
    new_sorted = new_df.sort_values("frequency_mhz")
    # Merge using nearest match within 0.1 MHz
    merged = pd.merge_asof(
        new_sorted,
        baseline_sorted,
        on="frequency_mhz",
        suffixes=("_new", "_base"),
        direction="nearest",
        tolerance=0.1,
    )
    findings: List[Finding] = []
    for _, row in merged.iterrows():
        freq = row["frequency_mhz"]
        new_power = row["power_db_new"]
        base_power = row.get("power_db_base")
        if pd.isna(base_power):
            # Frequency not present in baseline; treat as suspicious
            score = min(100.0, max(0.0, 50 + (new_power + 100)))  # scale based on power
            description = (
                f"Frequency {freq:.3f} MHz present in new scan but absent in baseline."
            )
            findings.append(
                Finding(
                    freq=float(freq),
                    score=float(score),
                    description=description,
                    present_in_baseline=False,
                )
            )
        else:
            diff = new_power - base_power
            if diff > threshold_db:
                score = min(100.0, (diff - threshold_db) * 10 + 50)
                description = (
                    f"Power at {freq:.3f} MHz increased by {diff:.1f} dB over baseline."
                )
                findings.append(
                    Finding(
                        freq=float(freq),
                        score=float(score),
                        description=description,
                        present_in_baseline=True,
                    )
                )
    # Sort by descending score and truncate
    findings.sort(key=lambda f: f.score, reverse=True)
    return findings[:max_findings]