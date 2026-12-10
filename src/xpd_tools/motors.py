"""Moved to :mod:`xpd_tools.devices.motors`; kept so existing imports still work."""

from xpd_tools.devices.motors import (
    FlyscanMotor,
    RotationMotor,
    VelocityRespectingMotorMock,
)

__all__ = [
    "FlyscanMotor",
    "RotationMotor",
    "VelocityRespectingMotorMock",
]
