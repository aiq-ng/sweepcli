"""
Radio abstraction layer.

The radios package contains classes that encapsulate the details of
interacting with different SDR hardware. Each radio exposes a
``scan_range`` method that performs a sweep across a frequency range
and returns a path to a file containing the result. When the
underlying hardware tools are not installed, the radio classes will
simulate data to allow testing of higher‑level logic.
"""

from .base import Radio, get_radio_presets, get_radio_profile
from .rtlsdr import RTLSDR
from .hackrf import HackRF
from .bladerf import BladeRF

__all__ = [
    "Radio",
    "RTLSDR",
    "HackRF",
    "BladeRF",
    "get_radio_profile",
    "get_radio_presets",
]
