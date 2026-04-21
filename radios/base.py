"""
Abstract base class for radios.

This module defines the ``Radio`` base class which provides a common
interface for all radio implementations. Subclasses should override
the ``scan_range`` method to perform a wideband sweep across a
frequency range. A default implementation is provided that will
simulate scan data if the associated executable is not available on
the host system. This makes development and testing possible
without actual hardware or binary tools installed.
"""

from __future__ import annotations

import os
import random
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

import numpy as np
import pandas as pd

from sweepcli.storage import save_artifact


RADIO_PROFILES = {
    "rtlsdr": {
        "chunk_span_mhz": 32.0,
        "chunk_overlap_mhz": 2.0,
        "presets": {
            "full": (24.0, 1766.0),
            "vhf_uhf": (118.0, 960.0),
            "ism": (300.0, 928.0),
        },
    },
    "hackrf": {
        "chunk_span_mhz": 100.0,
        "chunk_overlap_mhz": 5.0,
        "presets": {
            "full": (1.0, 6000.0),
            "vhf_uhf": (118.0, 960.0),
            "ism": (300.0, 928.0),
        },
    },
    "bladerf": {
        "chunk_span_mhz": 80.0,
        "chunk_overlap_mhz": 4.0,
        "presets": {
            "full": (70.0, 6000.0),
            "vhf_uhf": (118.0, 960.0),
            "ism": (300.0, 928.0),
        },
    },
}


class Radio:
    """Base class for SDR hardware wrappers."""

    #: Name of the radio implementation (overridden by subclasses).
    name: str = "radio"
    #: Name of the executable used to perform scans. Subclasses must
    #: set this to the actual command line tool (e.g. ``rtl_power``).
    executable: Optional[str] = None

    def __init__(self, case_name: str) -> None:
        self.case_name = case_name

    def is_available(self) -> bool:
        """Return true if the required executable is available in PATH."""
        return bool(self.executable and shutil.which(self.executable))

    def scan_range(
        self,
        freq_start_mhz: float,
        freq_end_mhz: float,
        duration_seconds: int = 10,
        bins: int = 1024,
    ) -> Tuple[Path, pd.DataFrame]:
        """Perform a scan across the specified frequency range.

        Subclasses should override this method to implement real
        scanning via their associated tools. The default implementation
        falls back to generating synthetic data if the tool is not
        available.

        Parameters
        ----------
        freq_start_mhz:
            Starting frequency in MHz.
        freq_end_mhz:
            Ending frequency in MHz.
        duration_seconds:
            Duration of the sweep. Tools may ignore this parameter.
        bins:
            Number of frequency bins to sample in the synthetic data.

        Returns
        -------
        (pathlib.Path, pandas.DataFrame)
            A tuple containing the path to the saved CSV file and
            the DataFrame containing the scan results.
        """
        if self.is_available():
            return self._run_tool_scan(freq_start_mhz, freq_end_mhz, duration_seconds)
        else:
            return self._simulate_scan(freq_start_mhz, freq_end_mhz, bins)

    # -- helper methods for subclasses --
    def _run_tool_scan(
        self, freq_start_mhz: float, freq_end_mhz: float, duration_seconds: int
    ) -> Tuple[Path, pd.DataFrame]:
        """Execute the underlying command line tool to perform a real scan.

        Subclasses must implement this method. It should return a tuple
        of (path, DataFrame).
        """
        raise NotImplementedError

    def _simulate_scan(
        self, freq_start_mhz: float, freq_end_mhz: float, bins: int
    ) -> Tuple[Path, pd.DataFrame]:
        """Generate synthetic scan data when the tool is unavailable.

        Creates a CSV file with two columns: ``frequency_mhz`` and
        ``power_db``. Power values are random within a plausible range.
        The file is saved in the case directory via ``save_artifact``.
        """
        freqs = np.linspace(freq_start_mhz, freq_end_mhz, bins)
        # Generate synthetic power levels between -90 and -30 dB
        powers = -90 + (np.random.rand(bins) * 60)
        df = pd.DataFrame({"frequency_mhz": freqs, "power_db": powers})
        # Name the file using current time and range
        timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        file_name = f"simulated_{self.name}_{freq_start_mhz:.0f}-{freq_end_mhz:.0f}_{timestamp}.csv"
        csv_bytes = df.to_csv(index=False).encode("utf-8")
        path = save_artifact(self.case_name, file_name, csv_bytes)
        return path, df


def get_radio_profile(radio_name: str) -> dict:
    """Return the scan profile for a supported radio."""
    profile = RADIO_PROFILES.get(radio_name)
    if not profile:
        raise KeyError(f"Unknown radio profile: {radio_name}")
    return profile


def get_radio_presets(radio_name: str) -> dict:
    """Return preset coverage ranges for a supported radio."""
    return get_radio_profile(radio_name)["presets"]
