import importlib

import pytest

NSLSII = "nslsii.ophyd_async.devices"

OLD_TO_NEW = {
    "xpd_tools.light_path": ["xpd_tools.devices.uvvis.light_path"],
    "xpd_tools.machine": [NSLSII],
    "xpd_tools.motors": ["xpd_tools.devices.motors"],
    "xpd_tools.pumps": ["xpd_tools.devices.pumps"],
    "xpd_tools.shutter": [NSLSII, f"{NSLSII}.shutter", "xpd_tools.devices.shutters"],
    "xpd_tools.detectors.dexela": ["xpd_tools.devices.detectors.dexela"],
    "xpd_tools.detectors.emergent_vision": [
        "xpd_tools.devices.detectors.emergent_vision"
    ],
    "xpd_tools.detectors.panda": ["xpd_tools.devices.detectors.panda"],
    "xpd_tools.detectors.pilatus4": ["xpd_tools.devices.detectors.pilatus4"],
    "xpd_tools.detectors.prosilica": ["xpd_tools.devices.detectors.prosilica"],
    "xpd_tools.detectors.qepro": ["xpd_tools.devices.uvvis.qepro"],
    "xpd_tools.detectors.utils": ["xpd_tools.devices.detectors.utils"],
    "xpd_tools.detectors.vimba": ["xpd_tools.devices.detectors.vimba"],
    "xpd_tools.detectors": ["xpd_tools.devices"],
}


@pytest.mark.parametrize(("old_path", "new_paths"), OLD_TO_NEW.items())
def test_old_module_path_gives_the_same_objects(old_path, new_paths):
    old = importlib.import_module(old_path)
    new = [importlib.import_module(path) for path in new_paths]
    assert old.__all__
    for attr in old.__all__:
        assert any(getattr(module, attr, None) is getattr(old, attr) for module in new)
