"""
bladeRF radio implementation.

The Nuand bladeRF does not have a simple one‑shot sweep tool like
rtl_power or hackrf_sweep. Instead, users typically capture IQ
samples and then perform their own transforms offline. For the
purposes of this CLI, we fall back to the simulated scan provided by
the base class when bladeRF hardware is selected. This allows the
application to operate consistently across radios while making it
clear that bladeRF support is limited to targeted capture in
future versions.
"""

from __future__ import annotations

from typing import Tuple

import pandas as pd

from .base import Radio


class BladeRF(Radio):
    name = "bladerf"
    # Set executable to None so that ``is_available`` returns False. This
    # ensures the base class falls back to simulation until we
    # implement real bladeRF support.
    executable = None

    def _run_tool_scan(self, *args, **kwargs) -> Tuple[str, pd.DataFrame]:  # pragma: no cover
        # Not implemented: there is no simple bladeRF sweep tool. We
        # intentionally do not implement this method to signal that
        # simulation will be used instead.
        raise NotImplementedError