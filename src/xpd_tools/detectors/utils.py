"""Old import path, kept working; the code is in :mod:`xpd_tools.devices`."""

from xpd_tools.devices.detectors.utils import (
    get_detector_acq_times,
    set_plugin_queue_sizes,
    set_proc_filter_type,
)

__all__ = [
    "get_detector_acq_times",
    "set_plugin_queue_sizes",
    "set_proc_filter_type",
]
