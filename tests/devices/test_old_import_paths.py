import importlib

import pytest

NSLSII = "nslsii.ophyd_async.devices"

# Old paths kept only for the XPD-D tomography and Psylotech code, which switches
# once its in-flight work is on main.
OLD_TO_NEW = {
    "xpd_tools.motors": ["xpd_tools.devices.motors"],
    "xpd_tools.shutter": [NSLSII, f"{NSLSII}.shutter", "xpd_tools.devices.shutters"],
    "xpd_tools.detectors.dexela": ["xpd_tools.devices.detectors.dexela"],
    "xpd_tools.detectors.pilatus4": ["xpd_tools.devices.detectors.pilatus4"],
    "xpd_tools.detectors.utils": ["xpd_tools.devices.detectors.utils"],
    "xpd_tools.detectors": ["xpd_tools.devices"],
}


@pytest.mark.parametrize(("old_path", "new_paths"), OLD_TO_NEW.items())
def test_old_module_path_gives_the_same_objects(old_path, new_paths):
    old = importlib.import_module(old_path)
    new = [importlib.import_module(path) for path in new_paths]
    assert old.__all__
    for attr in old.__all__:
        assert any(getattr(module, attr, None) is getattr(old, attr) for module in new)
