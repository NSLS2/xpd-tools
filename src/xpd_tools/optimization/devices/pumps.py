"""Syringe pump device classes for 28-ID-2 — re-exported from xpd_tools.devices."""

from xpd_tools.devices import (
    DDSSyringeAxis,
    DDSSyringeController,
    UltraSyringePump,
    rate_limits,
    rate_unit_converter,
    validate_pump_settings,
    vol_unit_converter,
)

# Backward-compatible aliases for the old ophyd class names
SyrngDDS = DDSSyringeController
SyrngDDSAxis = DDSSyringeAxis
SyrngUltra = UltraSyringePump

__all__ = [
    "DDSSyringeAxis",
    "DDSSyringeController",
    "UltraSyringePump",
    "SyrngDDS",
    "SyrngDDSAxis",
    "SyrngUltra",
    "rate_limits",
    "rate_unit_converter",
    "validate_pump_settings",
    "vol_unit_converter",
]
