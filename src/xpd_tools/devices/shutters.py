"""XPD's fast shutter, and plan stubs that check or set any shutter's state.

The photon and PPS shutters are nslsii's (`nslsii.ophyd_async.devices`).
"""

import asyncio
from collections.abc import Callable, Hashable, Sequence

from bluesky import plan_stubs as bps
from bluesky.protocols import Reading, Subscribable
from nslsii.ophyd_async.devices import Shutter
from ophyd_async.core import (
    DEFAULT_TIMEOUT,
    AsyncMovable,
    AsyncStatus,
    DeviceMock,
    StrictEnum,
    default_mock_class,
    derived_signal_r,
    observe_signals_value,
    set_mock_value,
    wait_for_value,
)
from ophyd_async.epics.core import EpicsDevice, epics_signal_r
from ophyd_async.epics.motor import Motor

#: The raw value of a fast shutter position switch when the shutter is in that
#: position: the switches read "SW Low" (False) when made.
FAST_SHUTTER_SWITCH_MADE = False


def _made(raw: bool) -> bool:
    """Whether a fast shutter position switch is made, from its raw value."""
    return raw == FAST_SHUTTER_SWITCH_MADE


class FastShutterStatus(StrictEnum):
    """Fast shutter status; equal to nslsii's `ShutterStatus` member of the same value.

    ``UNKNOWN`` is anything the switches and motor do not positively agree on, so
    `ensure_shutter_state` actuates it whether it is asked to open or close.
    """

    OPEN = "Open"
    CLOSED = "Not Open"
    UNKNOWN = "Unknown"


def _fast_shutter_status(
    open_switch: bool,
    closed_switch: bool,
    position: float,
    open_position: float,
    closed_position: float,
    tolerance: float,
) -> FastShutterStatus:
    """Combine the fast shutter's raw switch values and motor position.

    Open or closed only when that end's switch is made, the other switch is not,
    and the motor is within ``tolerance`` of that end; anything else, including
    both or neither switch made or a motor that disagrees, is unknown.
    """
    if (
        _made(open_switch)
        and not _made(closed_switch)
        and abs(position - open_position) <= tolerance
    ):
        return FastShutterStatus.OPEN
    if (
        _made(closed_switch)
        and not _made(open_switch)
        and abs(position - closed_position) <= tolerance
    ):
        return FastShutterStatus.CLOSED
    return FastShutterStatus.UNKNOWN


class MockFastShutter(DeviceMock["FastShutter"]):
    """Mock fast shutter that starts closed, with instant moves.

    The switch at each end is made when the motor reaches it.
    """

    async def connect(self, device: "FastShutter") -> None:
        def _update_switches(readings: dict[str, Reading[float]]) -> None:
            (reading,) = readings.values()
            position = reading["value"]
            for switch, switch_position in (
                (device.open_switch, device.open_position),
                (device.closed_switch, device.closed_position),
            ):
                made = position == switch_position
                set_mock_value(
                    switch,
                    FAST_SHUTTER_SWITCH_MADE if made else not FAST_SHUTTER_SWITCH_MADE,
                )

        set_mock_value(device.motor.user_setpoint, device.closed_position)
        set_mock_value(device.motor.user_readback, device.closed_position)
        device.motor.user_readback.subscribe_reading(_update_switches)


@default_mock_class(MockFastShutter)
class FastShutter(EpicsDevice, Subscribable[bool], AsyncMovable[bool]):
    """The XPD-D fast shutter, driven by moving its rotation motor.

    The IOC's open/close command records are not used: the shutter moves its
    motor to the open or closed angle itself. Its state is read from the
    physical position switches, which read "SW Low" when made; the motor
    position is only a cross-check.

    The status is open or closed only when that end's switch is made, the other
    is not, and the motor is within ``tolerance`` of that end; anything else is
    ``UNKNOWN``, which `ensure_shutter_state` always actuates. After every open
    or close the motor position must agree with the switches, otherwise an error
    names both readings.

    Parameters
    ----------
    prefix : str, default "XF:28IDC-ES:1{Sh2:Exp-Ax:5}"
        The PV prefix of the shutter axis; the motor record is ``{prefix}Mtr``.
    switch_prefix : str, default "XF:28IDC-ES:1{Sh:Exp}"
        The PV prefix of the position switches ``Sw:Opn1-Sts`` and
        ``Sw:Cls1-Sts``.
    open_position : float, default -20.0
        The motor position, in degrees, at which the shutter is open.
    closed_position : float, default 20.0
        The motor position, in degrees, at which the shutter is closed.
    tolerance : float, default 0.5
        How far, in degrees, the motor may be from a position and still agree
        with the switches.
    name : str, default ""
        The name of the device.

    Attributes
    ----------
    motor : Motor
        The shutter's rotation motor.
    open_switch : EpicsSignalR[bool]
        The open position switch, False ("SW Low") when made.
    closed_switch : EpicsSignalR[bool]
        The closed position switch, False ("SW Low") when made.
    status : SignalR[FastShutterStatus]
        Open or closed only when both switches and the motor agree, otherwise
        ``UNKNOWN``.
    settle_time : float
        Seconds `set` waits after the switches confirm a move; very short
        because the status already comes from the position switches.
    """

    settle_time: float = 0.05

    def __init__(
        self,
        prefix: str = "XF:28IDC-ES:1{Sh2:Exp-Ax:5}",
        switch_prefix: str = "XF:28IDC-ES:1{Sh:Exp}",
        open_position: float = -20.0,
        closed_position: float = 20.0,
        tolerance: float = 0.5,
        name: str = "",
    ):
        if abs(open_position - closed_position) <= tolerance:
            raise ValueError(
                "open_position and closed_position must be further apart than "
                "tolerance."
            )
        self.open_position = open_position
        self.closed_position = closed_position
        self.tolerance = tolerance
        super().__init__(prefix, name=name)
        self.motor = Motor(f"{prefix}Mtr")
        self.open_switch = epics_signal_r(bool, f"{switch_prefix}Sw:Opn1-Sts")
        self.closed_switch = epics_signal_r(bool, f"{switch_prefix}Sw:Cls1-Sts")
        self.status = derived_signal_r(
            _fast_shutter_status,
            open_switch=self.open_switch,
            closed_switch=self.closed_switch,
            position=self.motor.user_readback,
            open_position=open_position,
            closed_position=closed_position,
            tolerance=tolerance,
        )
        # Maps a user callback to the status-signal wrapper registered for it.
        self._sub_translators: dict[
            Callable[[dict[str, Reading[bool]]], None],
            Callable[[dict[str, Reading[FastShutterStatus]]], None],
        ] = {}
        # Name the children now that they exist (see set_name).
        self.set_name(name)

    def set_name(self, name: str, *, child_name_separator: str | None = None) -> None:
        """Name the shutter, giving its children distinct names even if unnamed.

        The derived ``status`` keys its inputs by name, so the unnamed children
        an unnamed device gets (all ``""``) would overwrite each other and the
        status would never update. Unnamed, each child is named after its
        attribute instead.
        """
        super().set_name(name, child_name_separator=child_name_separator)
        if not name:
            for attr_name, child in self.children():
                child.set_name(attr_name, child_name_separator=child_name_separator)

    @AsyncStatus.wrap
    async def set(self, value: bool):
        """Open (True) or close (False) the shutter, then wait `settle_time`.

        Parameters
        ----------
        value : bool
            The desired state of the shutter (True for open, False for closed).
        """
        await self._command(value)
        await wait_for_value(
            self.status,
            FastShutterStatus.OPEN if value else FastShutterStatus.CLOSED,
            timeout=DEFAULT_TIMEOUT,
        )
        await asyncio.sleep(self.settle_time)

    def subscribe_reading(
        self, function: Callable[[dict[str, Reading[bool]]], None]
    ) -> None:
        """Subscribe to whether the shutter is open, read under the shutter's name.

        Parameters
        ----------
        function : Callable[[dict[str, Reading[bool]]], None]
            A function to call with the new reading.
        """

        def _translate(readings: dict[str, Reading[FastShutterStatus]]) -> None:
            translated: dict[str, Reading[bool]] = {}
            for reading in readings.values():
                translated[self.name] = {
                    **reading,
                    "value": reading["value"] == FastShutterStatus.OPEN,
                }
            function(translated)

        self._sub_translators[function] = _translate
        self.status.subscribe_reading(_translate)

    def clear_sub(self, function: Callable[[dict[str, Reading[bool]]], None]) -> None:
        """Remove a subscription previously passed to `subscribe_reading`.

        Parameters
        ----------
        function : Callable[[dict[str, Reading[bool]]], None]
            The callback to remove.
        """
        translator = self._sub_translators.pop(function)
        self.status.clear_sub(translator)

    async def _command(self, value: bool) -> None:
        """Open or close, confirmed by the switches, then check the position.

        The requested state counts as shown only when its switch is made and the
        other switch is not. Does not move if the switches already show it:
        moving to where the motor already is changes no switch.

        Raises
        ------
        TimeoutError
            If the switches do not show the requested state within
            ``DEFAULT_TIMEOUT`` of the move.
        RuntimeError
            If the motor position does not agree with the switches.
        """
        target = self.open_position if value else self.closed_position
        state = "open" if value else "closed"
        made, other = (
            (self.open_switch, self.closed_switch)
            if value
            else (self.closed_switch, self.open_switch)
        )

        async def _shown() -> None:
            # Keyed by identity: unnamed switches share the name "".
            made_value: bool | None = None
            other_value: bool | None = None
            async for signal, switch_value in observe_signals_value(made, other):
                if signal is made:
                    made_value = switch_value
                else:
                    other_value = switch_value
                if (
                    made_value is not None
                    and other_value is not None
                    and _made(made_value)
                    and not _made(other_value)
                ):
                    return

        made_now, other_now = await asyncio.gather(made.get_value(), other.get_value())
        if not (_made(made_now) and not _made(other_now)):
            await self.motor.set(target)
            try:
                await asyncio.wait_for(_shown(), timeout=DEFAULT_TIMEOUT)
            except TimeoutError as exc:
                raise TimeoutError(
                    f"{self.name}: the motor moved to {target}, but the switches "
                    f"did not show {state} within {DEFAULT_TIMEOUT} s. "
                    f"{await self._describe()}"
                ) from exc
        await self._check_position_agrees(target, state)

    async def _check_position_agrees(self, target: float, state: str) -> None:
        position = await self.motor.user_readback.get_value()
        if abs(position - target) > self.tolerance:
            raise RuntimeError(
                f"{self.name}: the switches show {state}, but "
                f"the motor is at {position}, not {target} (tolerance "
                f"{self.tolerance}). The switches and motor position disagree; "
                f"check the shutter before taking data. {await self._describe()}"
            )

    async def _describe(self) -> str:
        """Both readbacks, for error messages."""
        open_switch, closed_switch, position = await asyncio.gather(
            self.open_switch.get_value(),
            self.closed_switch.get_value(),
            self.motor.user_readback.get_value(),
        )
        return (
            f"Open switch {'made' if _made(open_switch) else 'not made'}, closed "
            f"switch {'made' if _made(closed_switch) else 'not made'}, motor at "
            f"{position}."
        )


AnyShutter = Shutter | FastShutter


def ensure_shutter_state(
    shutter: AnyShutter | Sequence[AnyShutter],
    desired_state: bool,
    allow_actuation: bool = False,
    group: Hashable | None = None,
    wait: bool = True,
    sleep_time: float | None = None,
):
    """Plan stub to guarantees that the shutter(s) is/are in the desired state.

    Parameters
    ----------
    shutter : Shutter | FastShutter | Sequence
        shutter(s) to guarantee the state of.
    desired_state : bool
        the state of the shutter (True for open, False for closed)
    allow_actuation : bool, default False
        whether to allow the plan to actuate the shutter if it is not in the
        desired state
    group : Hashable | None, optional
        the Bluesky group to use for the actuation, if any
    wait : bool, default True
        whether to wait for the shutter to reach the desired state after actuation
    sleep_time : float | None, optional
        Extra seconds to sleep after the actuated shutters report the desired
        state. By default none: each shutter's own `set` already waits its
        settle time.
    """
    shutters = list(shutter) if isinstance(shutter, Sequence) else [shutter]

    # Listed in order rather than keyed by name: unnamed shutters share "".
    shutter_statuses = []
    for s in shutters:
        shutter_statuses.append((yield from bps.rd(s.status)))

    # Each shutter's status enum has its own OPEN and CLOSED members (nslsii's
    # Shutter takes a status_enum). Anything but the desired one, such as a fast
    # shutter's UNKNOWN, counts as not there.
    member = "OPEN" if desired_state else "CLOSED"
    actuated: list[AnyShutter] = []
    for s, status in zip(shutters, shutter_statuses, strict=True):
        if status != getattr(type(status), member):
            if allow_actuation:
                yield from bps.abs_set(s, desired_state, group=group, wait=False)
                actuated.append(s)
            else:
                raise ValueError(
                    f"Shutter {s.name} is {status.name.lower()}, but"
                    f" the desired state is {'open' if desired_state else 'closed'}!"
                )

    if wait and actuated:
        yield from bps.wait(group=group, timeout=DEFAULT_TIMEOUT)
        if sleep_time:
            yield from bps.sleep(sleep_time)


def ensure_shutter_open(
    shutter: AnyShutter | Sequence[AnyShutter],
    allow_actuation: bool = False,
    group: Hashable | None = None,
    wait: bool = True,
    sleep_time: float | None = None,
):
    """Plan stub to guarantee that the shutter(s) is/are open.

    Parameters
    ----------
    shutter : Shutter | FastShutter | Sequence
        shutter(s) to guarantee the state of.
    allow_actuation : bool, default False
        whether to allow the plan to actuate the shutter if it is not in the
        desired state
    group : Hashable | None, optional
        the Bluesky group to use for the actuation, if any
    wait : bool, default True
        whether to wait for the shutter to reach the desired state after actuation
    sleep_time : float | None, optional
        Extra seconds to sleep after the actuated shutters report the desired
        state. By default none: each shutter's own `set` already waits its
        settle time.
    """
    yield from ensure_shutter_state(
        shutter,
        True,
        allow_actuation=allow_actuation,
        wait=wait,
        group=group,
        sleep_time=sleep_time,
    )


def ensure_shutter_closed(
    shutter: AnyShutter | Sequence[AnyShutter],
    allow_actuation: bool = True,
    group: Hashable | None = None,
    wait: bool = True,
    sleep_time: float | None = None,
):
    """Plan stub to guarantee that the shutter is closed.

    Parameters
    ----------
    shutter : Shutter | FastShutter | Sequence
        shutter(s) to guarantee the state of.
    allow_actuation : bool, default True
        whether to allow the plan to actuate the shutter if it is not in the
        desired state
    group : Hashable | None, optional
        the Bluesky group to use for the actuation, if any
    wait : bool, default True
            whether to wait for the shutter to reach the desired state after actuation
    sleep_time : float | None, optional
        Extra seconds to sleep after the actuated shutters report the desired
        state. By default none: each shutter's own `set` already waits its
        settle time.
    """
    yield from ensure_shutter_state(
        shutter,
        False,
        allow_actuation=allow_actuation,
        wait=wait,
        group=group,
        sleep_time=sleep_time,
    )
