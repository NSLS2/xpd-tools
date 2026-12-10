"""Old import path, kept working; the code is in :mod:`xpd_tools.devices`."""

from xpd_tools.devices.shutters.shutter import (
    FAST_SHUTTER_SWITCH_MADE,
    FastShutter,
    FastShutterStatus,
    InterlockAcknowledge,
    MockFastShutter,
    MockInterlockAcknowledge,
    MockShutter,
    PPSShutter,
    Shutter,
    ShutterStatus,
    ensure_shutter_closed,
    ensure_shutter_open,
    ensure_shutter_state,
)

__all__ = [
    "FAST_SHUTTER_SWITCH_MADE",
    "ensure_shutter_closed",
    "ensure_shutter_open",
    "ensure_shutter_state",
    "FastShutter",
    "FastShutterStatus",
    "InterlockAcknowledge",
    "MockFastShutter",
    "MockInterlockAcknowledge",
    "MockShutter",
    "PPSShutter",
    "Shutter",
    "ShutterStatus",
]
