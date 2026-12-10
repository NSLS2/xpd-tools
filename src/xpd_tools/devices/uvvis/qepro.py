# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///

"""Ophyd-async interface for QEPro spectrometers.

qepro.correction    -- Dark, Reference, None
qepro.spectrum_type -- Corrected Sample (fluorescence),
    Absorption, Reference, Dark
qepro.x_axis        -- wavelength array
qepro.output        -- spectrum array
"""

import asyncio
from typing import Annotated as A

import numpy as np
from ophyd_async.core import (
    Array1D,
    AsyncStatus,
    DeviceConnector,
    DeviceMock,
    SignalR,
    SignalRW,
    StandardReadable,
    callback_on_mock_put,
    default_mock_class,
    observe_value,
    set_mock_value,
)
from ophyd_async.core import StandardReadableFormat as Format
from ophyd_async.epics.core import EpicsDevice, PvSuffix


class QEProTEC(StandardReadable, EpicsDevice):
    """Thermoelectric cooler settings for a QEPro spectrometer."""

    tec: A[SignalRW[bool], PvSuffix.rbv("TEC")]
    tec_temp: A[SignalRW[float], PvSuffix.rbv("TEC_TEMP"), Format.CONFIG_SIGNAL]
    curr_tec_temp: A[SignalR[float], PvSuffix("CURR_TEC_TEMP_RBV")]

    def __init__(
        self,
        prefix: str = "",
        *,
        tolerance: float = 1.0,
        name: str = "",
        connector: DeviceConnector | None = None,
    ) -> None:
        self.tolerance = tolerance
        super().__init__(prefix, name=name, connector=connector)

    @AsyncStatus.wrap
    async def set(self, value: float) -> None:
        """Set the cooler temperature setpoint and wait for an in-tolerance reading.

        Returns immediately when the current temperature is already within tolerance.
        Enables the TEC cooler only if it is not already on, so repeated calls do
        not toggle it unnecessarily.
        """
        updates = observe_value(self.curr_tec_temp)
        try:
            await anext(updates)  # prime subscription before writes
            await self.tec_temp.set(value)
            if not await self.tec.get_value():
                await self.tec.set(True)
            current = await self.curr_tec_temp.get_value()
            if abs(current - value) < self.tolerance:
                return
            async for current in updates:
                if abs(current - value) < self.tolerance:
                    return
        finally:
            await updates.aclose()


class QEProMock(DeviceMock["QEPro"]):
    """Deterministic QEPro behaviour for mock-mode tests and startup.

    Notes
    -----
    Spectra span 200-1000 nm in 801 points, and ``output`` follows
    ``spectrum_type``: ``"Absorbtion"`` gives a broad absorbance band at 380 nm,
    ``"Corrected Sample"`` gives a 365 nm LED line plus a strong
    photoluminescence peak at 520 nm, and any other type gives zeros. Writing
    ``acquire`` completes the collection cycle on the next event-loop turn.
    """

    async def connect(self, device: "QEPro") -> None:
        """Set spectra that follow ``spectrum_type`` and complete acquisitions."""
        x_axis = np.linspace(200.0, 1000.0, 801)
        led = 3000.0 * np.exp(-0.5 * ((x_axis - 365.0) / 5.0) ** 2)
        fluorescence = led + 5000.0 * np.exp(-0.5 * ((x_axis - 520.0) / 15.0) ** 2)
        absorbance = 0.8 * np.exp(-0.5 * ((x_axis - 380.0) / 60.0) ** 2) + 0.02
        spectra = {"Absorbtion": absorbance, "Corrected Sample": fluorescence}

        set_mock_value(device.serial, "SIM-QEPRO")
        set_mock_value(device.model, "QEPro")
        set_mock_value(device.status, "No Error")
        set_mock_value(device.status_msg, "Idle")
        set_mock_value(device.device_connected, True)
        set_mock_value(device.check_status, False)
        set_mock_value(device.features, 63)
        set_mock_value(device.strobe, False)
        set_mock_value(device.electric_dark_correction, False)
        set_mock_value(device.non_linearity_correction, False)
        set_mock_value(device.shutter, False)
        set_mock_value(device.tec_device.tec, False)
        set_mock_value(device.tec_device.tec_temp, 20.0)
        set_mock_value(device.tec_device.curr_tec_temp, 20.0)
        set_mock_value(device.light_source, False)
        set_mock_value(device.light_source_intensity, 0.0)
        set_mock_value(device.light_source_count, 0)
        set_mock_value(device.num_spectra, 1)
        set_mock_value(device.spectra_collected, 0)
        set_mock_value(device.int_min_time, 1.0)
        set_mock_value(device.int_max_time, 10_000.0)
        set_mock_value(device.integration_time, 100.0)
        set_mock_value(device.buff_min_capacity, 1)
        set_mock_value(device.buff_max_capacity, 3)
        set_mock_value(device.buff_capacity, 3)
        set_mock_value(device.buff_element_count, 0)
        set_mock_value(device.output, absorbance)
        set_mock_value(device.sample, fluorescence)
        set_mock_value(device.dark, np.zeros_like(x_axis))
        set_mock_value(device.reference, np.full_like(x_axis, 100.0))
        set_mock_value(device.formatted_spectrum_len, len(x_axis))
        set_mock_value(device.x_axis, x_axis)
        set_mock_value(device.x_axis_format, "Wavelength")
        set_mock_value(device.dark_available, True)
        set_mock_value(device.ref_available, True)
        set_mock_value(device.acquire, False)
        set_mock_value(device.collect_mode, "Average")
        set_mock_value(device.spectrum_type, "Absorbtion")
        set_mock_value(device.correction, "Reference")
        set_mock_value(device.trigger_mode, "Normal")

        def _on_tec_temp_write(temp: float) -> None:
            set_mock_value(device.tec_device.curr_tec_temp, temp)

        def _on_acquire_write(collect: bool) -> None:
            if collect:
                asyncio.get_running_loop().call_soon(
                    set_mock_value, device.acquire, False
                )

        def _on_spectrum_type_write(spectrum_type: str) -> None:
            set_mock_value(
                device.output, spectra.get(spectrum_type, np.zeros_like(x_axis))
            )

        callback_on_mock_put(device.tec_device.tec_temp, _on_tec_temp_write)
        callback_on_mock_put(device.acquire, _on_acquire_write)
        callback_on_mock_put(device.spectrum_type, _on_spectrum_type_write)


@default_mock_class(QEProMock)
class QEPro(StandardReadable, EpicsDevice):
    """Ophyd-async device interface for a QEPro spectrometer."""

    # Device information
    serial: A[SignalR[str], PvSuffix("SERIAL")]
    model: A[SignalR[str], PvSuffix("MODEL")]

    # Device status
    status: A[SignalR[str], PvSuffix("STATUS")]
    status_msg: A[SignalR[str], PvSuffix("STATUS_MSG")]
    device_connected: A[SignalR[bool], PvSuffix("CONNECTED_RBV")]
    check_status: A[SignalRW[bool], PvSuffix("CHECK_STATUS")]
    features: A[SignalR[int], PvSuffix("FEATURES_RBV")]

    # Togglable features
    strobe: A[SignalRW[bool], PvSuffix.rbv("STROBE")]
    electric_dark_correction: A[
        SignalRW[bool], PvSuffix.rbv("EDC"), Format.UNCACHED_SIGNAL
    ]
    non_linearity_correction: A[
        SignalRW[bool], PvSuffix.rbv("NLC"), Format.UNCACHED_SIGNAL
    ]
    shutter: A[SignalRW[bool], PvSuffix.rbv("SHUTTER")]

    # Thermal electric cooler
    tec_device: A[QEProTEC, PvSuffix(""), Format.CHILD]

    # Light source feature signals
    light_source: A[SignalRW[bool], PvSuffix.rbv("LIGHT_SOURCE")]
    light_source_intensity: A[SignalRW[float], PvSuffix.rbv("LIGHT_SOURCE_INTENSITY")]
    light_source_count: A[SignalR[int], PvSuffix("LIGHT_SOURCE_COUNT_RBV")]

    # Spectra averaging settings and current-scan count
    num_spectra: A[SignalRW[int], PvSuffix.rbv("NUM_SPECTRA"), Format.UNCACHED_SIGNAL]
    spectra_collected: A[SignalR[int], PvSuffix("SPECTRA_COLLECTED_RBV")]

    # Integration time settings in milliseconds
    int_min_time: A[SignalR[float], PvSuffix("INT_MIN_TIME_RBV")]
    int_max_time: A[SignalR[float], PvSuffix("INT_MAX_TIME_RBV")]
    integration_time: A[
        SignalRW[float], PvSuffix.rbv("INTEGRATION_TIME"), Format.UNCACHED_SIGNAL
    ]

    # Internal buffer settings
    buff_min_capacity: A[SignalR[int], PvSuffix("BUFF_MIN_CAPACITY_RBV")]
    buff_max_capacity: A[SignalR[int], PvSuffix("BUFF_MAX_CAPACITY_RBV")]
    buff_capacity: A[
        SignalRW[int], PvSuffix.rbv("BUFF_CAPACITY"), Format.UNCACHED_SIGNAL
    ]
    buff_element_count: A[SignalR[int], PvSuffix("BUFF_ELEMENT_COUNT_RBV")]

    # Formatted spectra
    output: A[SignalRW[Array1D[np.float64]], PvSuffix("OUTPUT"), Format.UNCACHED_SIGNAL]
    sample: A[SignalRW[Array1D[np.float64]], PvSuffix("SAMPLE"), Format.UNCACHED_SIGNAL]
    dark: A[SignalRW[Array1D[np.float64]], PvSuffix("DARK"), Format.UNCACHED_SIGNAL]
    reference: A[
        SignalRW[Array1D[np.float64]], PvSuffix("REFERENCE"), Format.UNCACHED_SIGNAL
    ]
    formatted_spectrum_len: A[SignalR[int], PvSuffix("FORMATTED_SPECTRUM_LEN_RBV")]

    # X-axis settings
    x_axis: A[SignalRW[Array1D[np.float64]], PvSuffix("X_AXIS"), Format.UNCACHED_SIGNAL]
    x_axis_format: A[SignalRW[str], PvSuffix.rbv("X_AXIS_FORMAT")]

    # Dark/reference availability
    dark_available: A[SignalR[bool], PvSuffix("DARK_AVAILABLE_RBV")]
    ref_available: A[SignalR[bool], PvSuffix("REF_AVAILABLE_RBV")]

    # Collection settings and trigger
    acquire: A[SignalRW[bool], PvSuffix.rbv("COLLECT")]
    collect_mode: A[SignalRW[str], PvSuffix.rbv("COLLECT_MODE"), Format.UNCACHED_SIGNAL]
    spectrum_type: A[
        SignalRW[str], PvSuffix.rbv("SPECTRUM_TYPE"), Format.UNCACHED_SIGNAL
    ]
    correction: A[SignalRW[str], PvSuffix.rbv("CORRECTION"), Format.UNCACHED_SIGNAL]
    trigger_mode: A[SignalRW[str], PvSuffix.rbv("TRIGGER_MODE")]

    def __init__(self, prefix: str = "", *, name: str = "") -> None:
        super().__init__(prefix, name=name)
        self.set_name(name, child_name_separator="_")

    async def has_nlc_feature(self) -> int:
        """Return the non-linearity correction feature bit."""
        return await self.features.get_value() & 32

    async def has_lightsource_feature(self) -> int:
        """Return the light source feature bit."""
        return await self.features.get_value() & 16

    async def has_edc_feature(self) -> int:
        """Return the electric dark correction feature bit."""
        return await self.features.get_value() & 8

    async def has_buffer_feature(self) -> int:
        """Return the internal buffer feature bit."""
        return await self.features.get_value() & 4

    async def has_tec_feature(self) -> int:
        """Return the thermoelectric cooler feature bit."""
        return await self.features.get_value() & 2

    async def has_irrad_feature(self) -> int:
        """Return the irradiance calibration feature bit."""
        return await self.features.get_value() & 1

    @AsyncStatus.wrap
    async def trigger(self) -> None:
        """Collect one spectrum and wait for its acquire cycle to finish."""
        updates = observe_value(self.acquire)
        try:
            await anext(updates)
            await self.acquire.set(True)
            collecting = False
            async for acquired in updates:
                if acquired:
                    collecting = True
                elif collecting:
                    return
        finally:
            await updates.aclose()
