"""QEPro spectrometer device for 28-ID-2 — re-exported from xpd_tools.detectors.

QEProTEC.set() / qepro.tec_device.set() enables the cooler before waiting for the
temperature to come within tolerance.

tec_temp.set() is write_only for setpoint WITHOUT enabling cooler or waiting for
temperature to come within tolerance.
"""

from xpd_tools.detectors.qepro import QEPro, QEProTEC

__all__ = ["QEPro", "QEProTEC"]
