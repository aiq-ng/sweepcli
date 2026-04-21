"""
Analysis modules for sweepcli.

These functions examine scan data and generate findings. The focus is
on rule‑based comparisons rather than machine learning; the goal is
transparency and predictability in the results.
"""

from .power_compare import compare_scans

__all__ = ["compare_scans"]