"""
RTL-SDR radio implementation.

Uses the rtl_power tool shipped with the osmocom rtl-sdr suite to
perform wideband sweeps. If rtl_power is not available on the host
system, falls back to the simulated scan provided by the base class.
"""

from __future__ import annotations

import csv
import subprocess
from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd

from .base import Radio
from sweepcli.storage import save_artifact


class RTLSDR(Radio):
    name = "rtlsdr"
    executable = "rtl_power"

    def _run_tool_scan(
        self, freq_start_mhz: float, freq_end_mhz: float, duration_seconds: int
    ) -> Tuple[Path, pd.DataFrame]:
        """Run rtl_power and parse the resulting data into a DataFrame.

        The function writes the raw rtl_power output to a temporary file
        and then parses the CSV lines into frequency and power
        columns. The resulting DataFrame contains one row per bin.
        """
        # Determine number of bins: 1024 default – calculate bin width in kHz
        freq_span_mhz = freq_end_mhz - freq_start_mhz
        bins = 1024
        bin_size_khz = (freq_span_mhz * 1_000) / bins
        # Compose command
        start_str = f"{freq_start_mhz:.0f}M"
        end_str = f"{freq_end_mhz:.0f}M"
        range_arg = f"{start_str}:{end_str}:{int(bin_size_khz)}k"
        # Use -1 to do a single sweep and exit
        cmd = [
            self.executable,
            "-f",
            range_arg,
            "-i",
            str(duration_seconds),
            "-1",
        ]
        # Capture stdout
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise RuntimeError(
                f"rtl_power exited with code {result.returncode}: {result.stderr.strip()}"
            )
        # Parse CSV lines
        lines = result.stdout.strip().splitlines()
        if not lines:
            raise RuntimeError("rtl_power produced no output")
        row = lines[-1].split(",")  # last row contains data
        # row format: date, time, hz_start, hz_end, hz_step, dbm_1, dbm_2, ...
        freq_start_hz = float(row[2])
        hz_step = float(row[4])
        dbm_values = [float(v) for v in row[5:]]
        freqs = freq_start_hz + hz_step * np.arange(len(dbm_values))
        freqs_mhz = freqs / 1e6
        df = pd.DataFrame({"frequency_mhz": freqs_mhz, "power_db": dbm_values})
        # Save raw output as artifact
        timestamp = row[0].replace("/", "-") + "_" + row[1].replace(":", "-")
        file_name = f"rtl_power_{freq_start_mhz:.0f}-{freq_end_mhz:.0f}_{timestamp}.csv"
        csv_bytes = df.to_csv(index=False).encode("utf-8")
        path = save_artifact(self.case_name, file_name, csv_bytes)
        return path, df