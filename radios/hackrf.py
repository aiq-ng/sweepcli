"""
HackRF radio implementation.

Wraps the hackrf_sweep tool to perform wideband sweeps. When
hackrf_sweep is unavailable, falls back to simulated data.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd

from .base import Radio
from sweepcli.storage import save_artifact


class HackRF(Radio):
    name = "hackrf"
    executable = "hackrf_sweep"

    def _run_tool_scan(
        self, freq_start_mhz: float, freq_end_mhz: float, duration_seconds: int
    ) -> Tuple[Path, pd.DataFrame]:
        """Run hackrf_sweep and parse its CSV output.

        hackrf_sweep prints one or more CSV lines to stdout. Each
        line contains: date, time, bin_size_hz, freq_start_mhz,
        freq_end_mhz, followed by dB readings for each bin. We parse
        the last line to obtain the most recent sweep.
        """
        # Compose command: specify frequency range and default dwell time
        range_arg = f"{freq_start_mhz}:{freq_end_mhz}"
        cmd = [self.executable, "-f", range_arg, "-g", "32", "-l", "40"]
        # We rely on hackrf_sweep's default behaviour of printing
        # continuously; the '-n 1' option to stop after one sweep isn't
        # standard, so we terminate after duration_seconds by sending
        # SIGINT.
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            stdout, stderr = proc.communicate(timeout=duration_seconds)
        except subprocess.TimeoutExpired:
            proc.terminate()
            stdout, stderr = proc.communicate()
        if proc.returncode not in (0, None):
            raise RuntimeError(
                f"hackrf_sweep exited with code {proc.returncode}: {stderr.strip()}"
            )
        lines = stdout.strip().splitlines()
        if not lines:
            raise RuntimeError("hackrf_sweep produced no output")
        row = lines[-1].split(",")
        # Format: date, time, bin_size_hz, freq_start_mhz, freq_end_mhz, dbm_1, dbm_2, ...
        bin_size_hz = float(row[2])
        freq_start = float(row[3])
        dbm_values = [float(v) for v in row[5:]]
        freqs = freq_start + (np.arange(len(dbm_values)) * bin_size_hz / 1e6)
        df = pd.DataFrame({"frequency_mhz": freqs, "power_db": dbm_values})
        # Save to artifact
        timestamp = row[0].replace("-", "") + row[1].replace(":", "").split(".")[0]
        file_name = f"hackrf_sweep_{freq_start_mhz:.0f}-{freq_end_mhz:.0f}_{timestamp}.csv"
        csv_bytes = df.to_csv(index=False).encode("utf-8")
        path = save_artifact(self.case_name, file_name, csv_bytes)
        return path, df