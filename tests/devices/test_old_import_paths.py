import importlib

import pytest

MOVED = ["light_path", "machine", "motors", "pumps", "shutter"]


@pytest.mark.parametrize("name", MOVED)
def test_old_module_path_gives_the_same_objects(name):
    old = importlib.import_module(f"xpd_tools.{name}")
    new = importlib.import_module(f"xpd_tools.devices.{name}")
    assert old.__all__
    for attr in old.__all__:
        assert getattr(old, attr) is getattr(new, attr)
