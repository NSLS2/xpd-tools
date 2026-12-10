"""Old import path, kept working; the code is in :mod:`xpd_tools.devices`."""

from xpd_tools.devices.motors.motors import (
    FlyscanMotor,
    RotationMotor,
    VelocityRespectingMotorMock,
)

__all__ = [
    "FlyscanMotor",
    "RotationMotor",
    "VelocityRespectingMotorMock",
]
