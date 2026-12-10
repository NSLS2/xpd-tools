"""Old import path, kept working; the code is in :mod:`xpd_tools.devices`."""

from xpd_tools.devices.detectors.dexela import (
    DEXELA_READOUT_TIME,
    DexelaBinningMode,
    DexelaDetector,
    DexelaDetectorMock,
    DexelaDriverIO,
    DexelaFullWellMode,
    DexelaReadoutMode,
    DexelaTriggerLogic,
    DexelaTriggerMode,
)

__all__ = [
    "DEXELA_READOUT_TIME",
    "DexelaBinningMode",
    "DexelaDetector",
    "DexelaDetectorMock",
    "DexelaDriverIO",
    "DexelaFullWellMode",
    "DexelaReadoutMode",
    "DexelaTriggerLogic",
    "DexelaTriggerMode",
]
