"""Old import path, kept working; the code is in :mod:`xpd_tools.devices`."""

from xpd_tools.devices.detectors.emergent_vision import (
    EVT_ACQUIRE_TIME_SCALE,
    EVT_READOUT_TIME,
    EmergentVisionDetector,
    EmergentVisionDetectorMock,
    EmergentVisionDriverIO,
    EmergentVisionTriggerLogic,
    EVTPixelFormat,
    framerate_for_period,
)

__all__ = [
    "EVT_ACQUIRE_TIME_SCALE",
    "EVT_READOUT_TIME",
    "EmergentVisionDetector",
    "EmergentVisionDetectorMock",
    "EmergentVisionDriverIO",
    "EmergentVisionTriggerLogic",
    "EVTPixelFormat",
    "framerate_for_period",
]
