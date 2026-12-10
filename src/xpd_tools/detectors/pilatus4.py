"""Old import path, kept working; the code is in :mod:`xpd_tools.devices`."""

from xpd_tools.devices.detectors.pilatus4 import (
    Pilatus4CompressionAlgo,
    Pilatus4DataSource,
    Pilatus4Detector,
    Pilatus4DetectorMock,
    Pilatus4DriverIO,
    Pilatus4ExtGateMode,
    Pilatus4HDF5Format,
    Pilatus4ROIMode,
    Pilatus4TriggerLogic,
    Pilatus4TriggerMode,
    SimplonStreamVersion,
)

__all__ = [
    "Pilatus4CompressionAlgo",
    "Pilatus4DataSource",
    "Pilatus4Detector",
    "Pilatus4DetectorMock",
    "Pilatus4DriverIO",
    "Pilatus4ExtGateMode",
    "Pilatus4HDF5Format",
    "Pilatus4ROIMode",
    "Pilatus4TriggerLogic",
    "Pilatus4TriggerMode",
    "SimplonStreamVersion",
]
