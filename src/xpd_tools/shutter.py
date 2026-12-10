"""Old import path, kept working; the devices are now nslsii's or xpd-tools'."""

from nslsii.ophyd_async.devices import (
    InterlockAcknowledge,
    MockShutter,
    PPSShutter,
    Shutter,
    ShutterStatus,
)
from nslsii.ophyd_async.devices.shutter import MockInterlockAcknowledge

from xpd_tools.devices.shutters import (
    FAST_SHUTTER_SWITCH_MADE,
    FastShutter,
    FastShutterStatus,
    MockFastShutter,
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
