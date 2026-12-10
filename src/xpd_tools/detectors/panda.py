"""Old import path, kept working; the code is in :mod:`xpd_tools.devices`."""

from xpd_tools.devices.detectors.panda import (
    PANDA_CONFIG_PATH,
    PandAConfiguration,
    PandASettingsProvider,
    switch_panda_configuration,
)

__all__ = [
    "PANDA_CONFIG_PATH",
    "PandAConfiguration",
    "PandASettingsProvider",
    "switch_panda_configuration",
]
