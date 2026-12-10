"""Simulated devices matching the shape `plans/runtime.py` needs."""

from __future__ import annotations

import time
from collections.abc import Iterable, Sequence
from typing import Any

import numpy as np
from bluesky.run_engine import call_in_bluesky_event_loop
from ophyd import Component as Cpt
from ophyd import Device, Signal
from ophyd.status import DeviceStatus
from ophyd_async.core import (
    DeviceMock,
    callback_on_mock_execute,
    callback_on_mock_put,
    default_mock_class,
    set_mock_value,
)

from xpd_tools.optimization.devices import HalideDevices
from xpd_tools.devices import (
    DDSSyringeAxis,
    DDSSyringeAxisMock,
    UltraSyringePump,
    UltraSyringePumpMock,
    rate_limits,
)


class FakeQEPro(Device):
    """Simulated QEPro spectrometer: triggers pop a pre-loaded spectrum."""

    x_axis = Cpt(Signal, value=np.linspace(200.0, 950.0, 751))
    output = Cpt(Signal, value=np.zeros(751))
    spectrum_type = Cpt(Signal, value="Corrected Sample")
    correction = Cpt(Signal, value="Dark")

    def __init__(
        self,
        *args: Any,
        spectra: Sequence[np.ndarray] | None = None,
        fail_on_trigger: int | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.spectra = list(spectra or [])
        self.fail_on_trigger = fail_on_trigger
        self.trigger_count = 0

    def trigger(self) -> DeviceStatus:
        self.trigger_count += 1
        status = DeviceStatus(self)
        if self.fail_on_trigger == self.trigger_count:
            status.set_exception(RuntimeError("QEPro trigger failed"))
            return status
        if self.spectra:
            spectrum = self.spectra.pop(0)
            self.output.put(np.asarray(spectrum, dtype=float))
        status.set_finished()
        return status


class _SimulatedPumpMock(DeviceMock):
    """xpd-tools' pump mock, plus an infused-volume counter and test hooks.

    Main's mock (idle state, default 50 mL steel DDS panel, flow commands) runs
    first. On top: like the real pumps' IVOLUME:RBV, the counter grows by rate x
    running time, added when the pump stops; clearing resets it. A pump's
    `fail_start` or `fail_stop_call` makes the matching command fail.
    """

    async def connect(self, device: Any) -> None:
        base = (
            DDSSyringeAxisMock()
            if isinstance(device, DDSSyringeAxis)
            else UltraSyringePumpMock()
        )
        await base.connect(device)
        set_mock_value(device.read_infuse_rate_unit, "ul/min")
        set_mock_value(device.read_infused_unit, "ml")
        last: dict[str, Any] = {"target_unit": "ml", "target_vol": 0.0}

        def on_rate(value: float) -> None:
            set_mock_value(device.read_infuse_rate, value)
            device.configurations.append(
                {
                    "infuse_rate": value,
                    "infuse_unit": last.get("infuse_unit", "ul/min"),
                    "target_vol": last["target_vol"],
                    "target_unit": last["target_unit"],
                }
            )

        def on_rate_unit(value: str) -> None:
            last["infuse_unit"] = value
            set_mock_value(device.read_infuse_rate_unit, value)

        def on_start() -> None:
            device.start_count += 1
            if device.fail_start:
                raise RuntimeError(f"failed to start {device.name}")
            device.infusing_since = time.monotonic()
            set_mock_value(device.status, "Infusing")

        async def on_stop() -> None:
            device.stop_count += 1
            if device.fail_stop_call == device.stop_count:
                raise RuntimeError(f"failed to stop {device.name}")
            if device.infusing_since is not None:
                minutes = (time.monotonic() - device.infusing_since) / 60
                rate = await device.read_infuse_rate.get_value()
                infused = await device.read_infused.get_value()
                set_mock_value(device.read_infused, infused + rate / 1000 * minutes)
                device.infusing_since = None
            set_mock_value(device.status, "Idle")

        callback_on_mock_put(device.infuse_rate, on_rate)
        callback_on_mock_put(device.infuse_rate_unit, on_rate_unit)
        callback_on_mock_put(device.target_vol, lambda v: last.update(target_vol=v))
        callback_on_mock_put(
            device.target_vol_unit, lambda v: last.update(target_unit=v)
        )
        callback_on_mock_execute(device.pump_infuse, on_start)
        callback_on_mock_execute(device.pump_stop, on_stop)
        callback_on_mock_execute(
            device.clear_infused, lambda: set_mock_value(device.read_infused, 0.0)
        )


class _SimulatedPump:
    """Test hooks shared by the simulated pumps."""

    def _init_simulation(self) -> None:
        self.fail_start = False
        self.fail_stop_call: int | None = None
        self.start_count = 0
        self.stop_count = 0
        self.configurations: list[dict[str, Any]] = []
        self.infusing_since: float | None = None


@default_mock_class(_SimulatedPumpMock)
class SimulatedDDSAxis(DDSSyringeAxis, _SimulatedPump):
    """A DDS pump axis for simulated campaigns and tests (connect in mock mode)."""

    def __init__(self, prefix: str = "SIM:", name: str = "") -> None:
        self._init_simulation()
        super().__init__(prefix, name=name)


@default_mock_class(_SimulatedPumpMock)
class SimulatedUltraPump(UltraSyringePump, _SimulatedPump):
    """An Ultra pump for simulated campaigns and tests (connect in mock mode)."""

    def __init__(self, prefix: str = "SIM:", name: str = "") -> None:
        self._init_simulation()
        super().__init__(prefix, name=name)


def simulated_pump(pump_id: str) -> SimulatedDDSAxis | SimulatedUltraPump:
    """A simulated pump of the right kind for a pump id (`ultra*` or a DDS axis)."""
    if pump_id.startswith("ultra"):
        return SimulatedUltraPump(name=pump_id)
    return SimulatedDDSAxis(name=pump_id)


def sim_value(signal: Any) -> Any:
    """Read an ophyd-async signal's value outside a plan (needs a RunEngine)."""
    return call_in_bluesky_event_loop(signal.get_value())


def select_simulated_syringes(items: Iterable[Any]) -> None:
    """Show each item's syringe on its mock-connected DDS pump's panel.

    The real controller reports the syringe selected on its panel, and
    `configure_infusion` refuses a configuration that does not match it. In a
    simulation, the panel shows whatever syringe the campaign configured.

    Parameters
    ----------
    items : iterable
        Flow sources, dilution stages or wash cycles bound to their pumps.
    """
    for item in items:
        pump = item.pump
        if not isinstance(pump, DDSSyringeAxis):
            continue
        minimum, maximum = rate_limits(pump, item.material, item.syringe_ml)
        for direction in ("infuse", "withdraw"):
            set_mock_value(getattr(pump, f"read_min_{direction}"), minimum)
            set_mock_value(getattr(pump, f"read_min_{direction}_unit"), "nl/min")
            set_mock_value(getattr(pump, f"read_max_{direction}"), maximum)
            set_mock_value(getattr(pump, f"read_max_{direction}_unit"), "ml/min")


class FakeAreaDetector(Device):
    """Simulated X-ray area detector: just enough for trigger_and_read."""

    class Cam(Device):
        """Simulated cam plugin exposing acquire_time."""

        acquire_time = Cpt(Signal, value=0.1)

    cam = Cpt(Cam, "")
    images_per_set = Cpt(Signal, value=1)
    image = Cpt(Signal, value=1.0)

    def __init__(self, *args: Any, fail_trigger: bool = False, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fail_trigger = fail_trigger

    def trigger(self) -> DeviceStatus:
        status = DeviceStatus(self)
        if self.fail_trigger:
            status.set_exception(RuntimeError("X-ray trigger failed"))
        else:
            status.set_finished()
        return status


# Pump ids matching this package's own examples (examples/halide_example_class.ipynb,
# tests/optimization/conftest.py's fake_pumps) -- not any particular real beamline's
# device names, since xpd-profile-collection (which owned those) is being deprecated.
_PUMP_IDS = ("dds1_p1", "dds2_p1", "dds2_p2", "dds3_p1", "dds3_p2", "ultra1", "ultra2")


def build_xpd_objects() -> HalideDevices:
    """Build a full set of simulated devices for `BuildAgent.build_local()`.

    The pumps are ophyd-async devices, connected in mock mode by the bound plan.
    """
    devices = HalideDevices(
        {
            "led": Signal(name="led", value="Low"),
            "uv_shutter": Signal(name="uv_shutter", value="Low"),
            "fast_shutter": Signal(name="fast_shutter", value=20),
            "qepro": FakeQEPro(name="QEPro"),
            "xray_detector": FakeAreaDetector(name="xray_detector"),
        },
        mock=True,
    )
    devices.update({pump_id: simulated_pump(pump_id) for pump_id in _PUMP_IDS})
    return devices


def skip_waits(RE: Any) -> None:  # noqa: N803
    """
    Make `RE` treat every `sleep` message as instant, for fast simulated runs.

    The plans' waits (dilution wait_sec, wash duration_sec, optical settling,
    mixer equilibrium) are real hardware timing; simulated devices don't need them.
    Fake pumps then count almost no volume, so the refill check barely triggers.

    Args:
        - RE: A RunEngine driving simulated devices only.
    """

    async def _no_sleep(msg: Any) -> None:
        return None

    RE.register_command("sleep", _no_sleep)


def identity_wrap_xray_run(plan: Any, no_dark: bool) -> Any:
    """Passthrough `wrap_xray_run`."""
    del no_dark
    return plan
