"""Old import path, kept working; the devices are now nslsii's or xpd-tools'."""

from nslsii.ophyd_async.devices import (
    MockStorageRing,
    NSLS2OpsMode,
    NSLS2StorageRing,
)

__all__ = [
    "MockStorageRing",
    "NSLS2OpsMode",
    "NSLS2StorageRing",
]
