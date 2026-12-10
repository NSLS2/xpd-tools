"""Old import path, kept working; the code is in :mod:`xpd_tools.devices`."""

from xpd_tools.devices.uvvis.qepro import (
    QEPro,
    QEProMock,
    QEProTEC,
)

__all__ = [
    "QEPro",
    "QEProMock",
    "QEProTEC",
]
