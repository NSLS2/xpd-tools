"""Old import path, kept working; the code is in :mod:`xpd_tools.devices`."""

from xpd_tools.devices.detectors.vimba import (
    VIMBA_READOUT_TIME,
    VimbaDetector,
    VimbaDetectorMock,
    VimbaDriverIO,
    VimbaExposeOutModeAlvium,
    VimbaOverlapAlvium,
    VimbaTriggerLogic,
    VimbaTriggerSourceAlvium,
)

__all__ = [
    "VIMBA_READOUT_TIME",
    "VimbaDetector",
    "VimbaDetectorMock",
    "VimbaDriverIO",
    "VimbaExposeOutModeAlvium",
    "VimbaOverlapAlvium",
    "VimbaTriggerLogic",
    "VimbaTriggerSourceAlvium",
]
