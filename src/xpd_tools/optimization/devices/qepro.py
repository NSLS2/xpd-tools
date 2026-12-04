"""QEPro spectrometer device for 28-ID-2 — re-exported from xpd_tools.detectors.

QEProTEC.set() / qepro.tec_device.set() sets the temperature setpoint, enables
the cooler if it is currently off, and waits for curr_tec_temp to come within
tolerance.  Returns immediately when already within tolerance.

tec_temp.set() writes the setpoint only, with no wait and no cooler enable.
"""

from xpd_tools.detectors.qepro import QEPro, QEProTEC

__all__ = ["QEPro", "QEProTEC"]
