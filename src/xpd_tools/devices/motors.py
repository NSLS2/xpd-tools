"""Additional motor classes and helper functions for XPD beamline at NSLS-II."""

from typing import Protocol

from bluesky.protocols import Flyable, Preparable
from ophyd_async.core import (
    SignalR,
    default_mock_class,
    derived_signal_r,
)
from ophyd_async.epics.core import epics_signal_r
from ophyd_async.epics.motor import Motor as AsyncEpicsMotor
from ophyd_async.epics.motor import VeloAndAcclRespectingMotorMock


class FlyscanMotor(Flyable, Preparable, Protocol):
    """What :func:`xpd_tools.plans.single_axis_flyscan` needs of a motor.

    Any flyable motor with these members can be flown, e.g. :class:`RotationMotor`
    or the Psylotech rotation axis. The members are read-only properties so that
    a motor may provide a writable signal where a readable one is asked for.
    """

    @property
    def panda_encoder(self) -> int:
        """PandA encoder axis the motor's encoder is wired to."""
        ...

    @property
    def encoder_resolution(self) -> SignalR[float]:
        """Resolution of the encoder, in degrees per count."""
        ...

    @property
    def user_readback(self) -> SignalR[float]:
        """Position of the motor, in degrees."""
        ...

    @property
    def max_velocity(self) -> SignalR[float]:
        """Fastest the motor may be flown, in degrees per second."""
        ...

    @property
    def acceleration_time(self) -> SignalR[float]:
        """Time the motor takes to reach its velocity, in seconds."""
        ...


@default_mock_class(VeloAndAcclRespectingMotorMock)
class RotationMotor(AsyncEpicsMotor):
    """A motor that can be used for rotation scans.

    This class is a subclass of the AsyncEpicsMotor class and is used to represent
    a motor that can be used for rotation scans. It has additional attributes and
    methods that are specific to rotation scans.

    Parameters
    ----------
    prefix : str
        PV prefix of the motor record.
    name : str, optional
        Name of the device.
    panda_encoder : int, default 1
        PandA encoder axis this motor's encoder is wired to. Flyscans use the
        INENC, CALC and PCOMP blocks with this number, and the shared PULSE1
        block to drive the capture.
    """

    def __init__(self, prefix: str, name: str = "", *, panda_encoder: int = 1):
        super().__init__(prefix, name=name)
        self.panda_encoder = panda_encoder
        self.encoder_counts_per_rev = derived_signal_r(
            self.get_encoder_counts_per_rev,
            derived_units="counts",
            derived_precision=0,
            encoder_resolution=self.encoder_resolution,
        )
        self.encoder_counts = epics_signal_r(int, prefix + ".REP")

    def get_encoder_counts_per_rev(self, encoder_resolution: float) -> int:
        """Calculate the number of encoder counts per revolution.

        Parameters
        ----------
        encoder_resolution : float
            The resolution of the encoder in degrees per count.

        Returns
        -------
        int
            The number of encoder counts per revolution.
        """
        return round(360.0 / encoder_resolution)
