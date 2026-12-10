"""Old import path, kept working; the code is in :mod:`xpd_tools.devices`."""

from xpd_tools.devices.uvvis.light_path import (
    UVVisLightPath,
    UVVisLightPathMock,
)

__all__ = [
    "UVVisLightPath",
    "UVVisLightPathMock",
]
