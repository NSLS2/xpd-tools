"""QEPro spectrometer device for 28-ID-2 — re-exported from xpd_tools.detectors.

QEProTEC.set() / qepro.tec_device.set() sets the temperature setpoint and waits
for curr_tec_temp to come within tolerance.  It does NOT enable the cooler; call
qepro.tec_device.tec.set(True) separately before relying on active cooling.

tec_temp.set() writes the setpoint only, with no wait.
"""

from xpd_tools.detectors.qepro import QEPro, QEProTEC

__all__ = ["QEPro", "QEProTEC"]
