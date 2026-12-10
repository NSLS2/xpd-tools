import importlib

import pytest

OLD_TO_NEW = {
    "xpd_tools.light_path": "xpd_tools.devices.uvvis.light_path",
    "xpd_tools.machine": "xpd_tools.devices.machine.machine",
    "xpd_tools.motors": "xpd_tools.devices.motors.motors",
    "xpd_tools.pumps": "xpd_tools.devices.pumps.pumps",
    "xpd_tools.shutter": "xpd_tools.devices.shutters.shutter",
    "xpd_tools.detectors.dexela": "xpd_tools.devices.detectors.dexela",
    "xpd_tools.detectors.emergent_vision": (
        "xpd_tools.devices.detectors.emergent_vision"
    ),
    "xpd_tools.detectors.panda": "xpd_tools.devices.detectors.panda",
    "xpd_tools.detectors.pilatus4": "xpd_tools.devices.detectors.pilatus4",
    "xpd_tools.detectors.prosilica": "xpd_tools.devices.detectors.prosilica",
    "xpd_tools.detectors.qepro": "xpd_tools.devices.uvvis.qepro",
    "xpd_tools.detectors.utils": "xpd_tools.devices.detectors.utils",
    "xpd_tools.detectors.vimba": "xpd_tools.devices.detectors.vimba",
    "xpd_tools.detectors": "xpd_tools.devices",
}


@pytest.mark.parametrize(("old_path", "new_path"), OLD_TO_NEW.items())
def test_old_module_path_gives_the_same_objects(old_path, new_path):
    old = importlib.import_module(old_path)
    new = importlib.import_module(new_path)
    assert old.__all__
    for attr in old.__all__:
        assert getattr(old, attr) is getattr(new, attr)
