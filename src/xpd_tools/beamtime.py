"""Per-proposal routing metadata (the ``bt_*`` keys pdfstream reads), kept in Redis.

pdfstream files each run under
``{cycle}/{data_session}/{bt_piLast}_{bt_safN}_{bt_uid}``. xpdAcq keeps those ``bt_*``
keys in a beamtime YAML on each workstation and copies them into ``RE.md``, where they
outlive a proposal switch. Here they are kept once per proposal, keyed by
``data_session``, and added to each run for the proposal that is current when the run
opens. A run for a proposal with no record is refused, so nothing is filed under an
earlier proposal.
"""

import math
import uuid
from collections.abc import Callable, Generator, Mapping, MutableMapping
from dataclasses import asdict, dataclass
from typing import Any

from bluesky.preprocessors import msg_mutator
from bluesky.utils import Msg


class BeamtimeRoutingError(RuntimeError):
    """A run cannot be given routing metadata for the current proposal."""


@dataclass(frozen=True)
class BeamtimeRecord:
    """The routing metadata of one proposal's beamtime.

    Parameters
    ----------
    pi_last : str
        PI's last name (``bt_piLast``), spaces replaced by ``_`` as xpdAcq does.
    saf : str
        SAF number (``bt_safN``). A proposal can have several approved SAFs, so it is
        never derived.
    uid : str
        Short id (``bt_uid``), new for each beamtime started.
    wavelength : float | None
        Wavelength in angstroms (``bt_wavelength``), or None when not known.
    """

    pi_last: str
    saf: str
    uid: str
    wavelength: float | None = None

    def __post_init__(self) -> None:
        """Normalise the names and refuse empty ones or a non-positive wavelength."""
        for name in ("pi_last", "saf", "uid"):
            value = str(getattr(self, name)).strip().replace(" ", "_")
            if not value:
                raise ValueError(f"{name} must not be empty")
            object.__setattr__(self, name, value)
        wavelength = self.wavelength
        if wavelength is not None:
            if isinstance(wavelength, bool) or not isinstance(wavelength, int | float):
                raise TypeError(f"wavelength must be a number, not {wavelength!r}")
            if not (math.isfinite(wavelength) and wavelength > 0):
                raise ValueError(f"wavelength must be finite and > 0, not {wavelength}")
            object.__setattr__(self, "wavelength", float(wavelength))

    def run_metadata(self) -> dict[str, Any]:
        """Return the ``bt_*`` keys this record adds to a run's start document."""
        md: dict[str, Any] = {
            "bt_piLast": self.pi_last,
            "bt_safN": self.saf,
            "bt_uid": self.uid,
        }
        if self.wavelength is not None:
            md["bt_wavelength"] = self.wavelength
        return md


class Beamtimes:
    """Beamtime records, one per proposal, in a mapping keyed by ``data_session``.

    In a profile the mapping is a ``RedisJSONDict`` on the xpd-tools DB (prefix
    ``beamtime:``), so bsui and the Queue Server worker read the same records. It
    must not be the DB that holds ``RE.md``, which reads every key in its DB.
    """

    def __init__(self, store: MutableMapping[str, Any]) -> None:
        self._store = store

    def get(self, data_session: str) -> BeamtimeRecord | None:
        """Return the record for ``data_session``, or None if none was started."""
        value = self._store.get(data_session)
        return None if value is None else BeamtimeRecord(**value)

    def start(
        self,
        metadata: Mapping[str, Any],
        saf: str | int,
        *,
        pi_last: str | None = None,
        wavelength: float | None = None,
    ) -> BeamtimeRecord:
        """Start a beamtime for the proposal current in ``metadata`` (``RE.md``).

        Call it after sync-experiment, which sets ``data_session`` and
        ``proposal.pi_name``. It replaces any record that proposal already had.

        Parameters
        ----------
        metadata : Mapping
            ``RE.md``.
        saf : str | int
            SAF number for this beamtime.
        pi_last : str | None
            PI's last name. Defaults to the last word of ``proposal.pi_name``; pass it
            for a surname of more than one word.
        wavelength : float | None
            Wavelength in angstroms, if known.
        """
        data_session = metadata.get("data_session")
        if not data_session:
            raise BeamtimeRoutingError(
                "RE.md has no data_session: run sync-experiment for the proposal first"
            )
        if pi_last is None:
            pi_name = str((metadata.get("proposal") or {}).get("pi_name") or "")
            if not pi_name.split():
                raise BeamtimeRoutingError(
                    f"RE.md has no PI name for {data_session}: pass pi_last"
                )
            pi_last = pi_name.split()[-1]
        record = BeamtimeRecord(
            pi_last=pi_last,
            saf=str(saf),
            uid=uuid.uuid4().hex[:8],
            wavelength=wavelength,
        )
        self._store[data_session] = asdict(record)
        return record


def beamtime_routing(
    metadata: Mapping[str, Any], beamtimes: Beamtimes
) -> Callable[[Generator[Msg, Any, Any]], Generator[Msg, Any, Any]]:
    """Return a RunEngine preprocessor adding the current proposal's routing keys.

    Append it to ``RE.preprocessors``. At each ``open_run`` it reads ``data_session``
    from ``metadata`` (``RE.md``) and adds that proposal's ``bt_*`` keys, which win over
    any left in ``RE.md``. Every ``bt_*`` key comes from the record: one it does not
    set (e.g. ``bt_wavelength`` when unknown) is written as None, so an earlier
    beamtime's value left in ``RE.md`` never reaches the run. It refuses the run, before
    anything is written, when the proposal has no record, or when the plan's own
    metadata names another proposal (``None`` included) or other ``bt_*`` values (e.g.
    a ``user_md`` saved during an earlier beamtime).
    """

    def add_routing(msg: Msg) -> Msg:
        if msg.command != "open_run":
            return msg
        data_session = metadata.get("data_session")
        if not data_session:
            raise BeamtimeRoutingError("RE.md has no data_session: run start_beamtime")
        given = msg.kwargs.get("data_session")
        if "data_session" in msg.kwargs and given != data_session:
            raise BeamtimeRoutingError(
                f"the run's metadata names {given}, but the current proposal is "
                f"{data_session}"
            )
        record = beamtimes.get(data_session)
        if record is None:
            raise BeamtimeRoutingError(
                f"no beamtime started for {data_session}: run start_beamtime "
                "(proposal, saf) before taking data"
            )
        routing = record.run_metadata()
        for key in (*metadata, *msg.kwargs):
            if key.startswith("bt_"):
                routing.setdefault(key, None)
        conflicts = {
            key: msg.kwargs[key]
            for key, value in routing.items()
            if key in msg.kwargs and str(msg.kwargs[key]) != str(value)
        }
        if conflicts:
            raise BeamtimeRoutingError(
                f"the run's metadata {conflicts} differs from the beamtime of "
                f"{data_session} {routing}"
            )
        return msg._replace(kwargs={**msg.kwargs, **routing})

    def preprocessor(plan: Generator[Msg, Any, Any]) -> Generator[Msg, Any, Any]:
        return (yield from msg_mutator(plan, add_routing))

    return preprocessor
