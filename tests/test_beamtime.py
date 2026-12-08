"""Tests for per-proposal routing metadata and the preprocessor that adds it to runs."""

from fnmatch import fnmatchcase
from typing import Any

import bluesky.plans as bp
import pytest
from bluesky.run_engine import RunEngine
from redis_json_dict.redis_json_dict import RedisJSONDict

from xpd_tools.beamtime import (
    BeamtimeRecord,
    BeamtimeRoutingError,
    Beamtimes,
    beamtime_routing,
)


class FakeRedis:
    """The part of a Redis client that `RedisJSONDict` uses, kept in memory."""

    def __init__(self) -> None:
        self.data: dict[str, bytes] = {}

    def get(self, key: str) -> bytes | None:
        return self.data.get(key)

    def set(self, key: str, value: bytes) -> None:
        self.data[key] = value

    def delete(self, *keys: str) -> None:
        for key in keys:
            self.data.pop(key, None)

    def scan_iter(self, match: str):
        return (key.encode() for key in list(self.data) if fnmatchcase(key, match))

    def pipeline(self) -> "FakeRedis":
        return self

    def execute(self) -> None:
        pass


def sync_experiment(md: Any, proposal: str, pi_name: str) -> None:
    """What nslsii's sync-experiment writes: never a bt_* key."""
    md.update(
        {
            "data_session": f"pass-{proposal}",
            "cycle": "2026-3",
            "proposal": {"proposal_id": proposal, "pi_name": pi_name},
        }
    )


def beamtimes(redis: FakeRedis) -> Beamtimes:
    return Beamtimes(RedisJSONDict(redis, "beamtime:"))


def make_re(re_md_redis: FakeRedis, tools_redis: FakeRedis) -> RunEngine:
    """A RunEngine whose RE.md is DB 0, routed from the xpd-tools DB."""
    RE = RunEngine(RedisJSONDict(re_md_redis, ""))  # type: ignore (as in the profiles)
    RE.preprocessors.append(beamtime_routing(RE.md, beamtimes(tools_redis)))
    return RE


def start_docs(RE: RunEngine, plan) -> list[Any]:
    docs: list[Any] = []
    RE(plan, lambda name, doc: docs.append(doc) if name == "start" else None)
    return docs


def test_stale_bt_keys_left_in_re_md_do_not_reach_the_run():
    """TJ's 2026-11-10 runs: xpdAcq left an earlier beamtime's bt_* in RE.md."""
    re_md, tools = FakeRedis(), FakeRedis()
    RE = make_re(re_md, tools)
    RE.md.update({"bt_piLast": "Zhang", "bt_safN": "319732", "bt_uid": "77805a25"})
    sync_experiment(RE.md, "320961", "Sanjit Ghose")
    record = beamtimes(tools).start(RE.md, 319622)

    (start,) = start_docs(RE, bp.count([]))

    assert start["data_session"] == "pass-320961"
    assert (start["bt_piLast"], start["bt_safN"], start["bt_uid"]) == (
        "Ghose",
        "319622",
        record.uid,
    )


def test_run_is_refused_after_a_switch_with_no_beamtime_started():
    re_md, tools = FakeRedis(), FakeRedis()
    RE = make_re(re_md, tools)
    sync_experiment(RE.md, "320910", "Wei Zhang")
    beamtimes(tools).start(RE.md, 319732)
    sync_experiment(RE.md, "320961", "Sanjit Ghose")

    with pytest.raises(
        BeamtimeRoutingError, match="no beamtime started for pass-320961"
    ):
        start_docs(RE, bp.count([]))


@pytest.mark.parametrize(
    "md, message",
    [
        ({"bt_safN": "319732"}, "differs from the beamtime"),
        ({"bt_piLast": "Zhang"}, "differs from the beamtime"),
        ({"data_session": "pass-320910"}, "names pass-320910"),
    ],
)
def test_plan_metadata_from_another_beamtime_is_refused(md, message):
    """A user_md saved during an earlier beamtime must not file the run there."""
    re_md, tools = FakeRedis(), FakeRedis()
    RE = make_re(re_md, tools)
    sync_experiment(RE.md, "320961", "Sanjit Ghose")
    beamtimes(tools).start(RE.md, 319622)

    with pytest.raises(BeamtimeRoutingError, match=message):
        start_docs(RE, bp.count([], md=md))


def test_plan_metadata_that_agrees_is_kept():
    re_md, tools = FakeRedis(), FakeRedis()
    RE = make_re(re_md, tools)
    sync_experiment(RE.md, "320961", "Sanjit Ghose")
    beamtimes(tools).start(RE.md, "319622")

    (start,) = start_docs(
        RE, bp.count([], md={"bt_safN": 319622, "data_session": "pass-320961"})
    )

    assert start["bt_safN"] == "319622"


def test_a_beamtime_started_in_one_session_routes_runs_in_another():
    """bsui starts the beamtime; the Queue Server worker's runs carry it."""
    re_md, tools = FakeRedis(), FakeRedis()
    bsui, worker = make_re(re_md, tools), make_re(re_md, tools)
    sync_experiment(bsui.md, "320961", "Sanjit Ghose")
    first = beamtimes(tools).start(bsui.md, 319622, wavelength=0.1665)
    second = beamtimes(tools).start(bsui.md, 319622)

    (start,) = start_docs(worker, bp.count([]))

    assert second.uid != first.uid
    assert start["bt_uid"] == second.uid
    assert "bt_wavelength" not in start
    assert set(tools.data) == {"beamtime:pass-320961"}


def test_start_needs_a_proposal_and_a_pi():
    store = beamtimes(FakeRedis())
    with pytest.raises(BeamtimeRoutingError, match="no data_session"):
        store.start({}, 1)
    with pytest.raises(BeamtimeRoutingError, match="pass pi_last"):
        store.start({"data_session": "pass-1", "proposal": {"pi_name": ""}}, 1)

    record = store.start(
        {"data_session": "pass-1", "proposal": {"pi_name": "Ana de la Cruz"}},
        1,
        pi_last="de la Cruz",
    )

    assert record.pi_last == "de_la_Cruz"


@pytest.mark.parametrize("wavelength", [0, -1.0, float("nan"), float("inf")])
def test_record_refuses_a_wavelength_that_is_not_positive(wavelength):
    with pytest.raises(ValueError, match="wavelength"):
        BeamtimeRecord("Ghose", "319622", "a6f55bff", wavelength)


def test_plan_metadata_with_no_proposal_is_refused():
    """Copilot on #86: md={"data_session": None} replaced the proposal in RE.md."""
    re_md, tools = FakeRedis(), FakeRedis()
    RE = make_re(re_md, tools)
    sync_experiment(RE.md, "320961", "Sanjit Ghose")
    beamtimes(tools).start(RE.md, 319622)

    with pytest.raises(BeamtimeRoutingError, match="names None"):
        start_docs(RE, bp.count([], md={"data_session": None}))


@pytest.mark.parametrize("source", ["RE.md", "plan"])
@pytest.mark.parametrize(
    "stale", [{"bt_wavelength": 0.1823}, {"bt_experimenters": ["Zhang"]}]
)
def test_bt_keys_the_beamtime_does_not_set_do_not_reach_the_run(source, stale):
    """Copilot on #86: with no wavelength recorded, an earlier beamtime's was kept."""
    re_md, tools = FakeRedis(), FakeRedis()
    RE = make_re(re_md, tools)
    sync_experiment(RE.md, "320961", "Sanjit Ghose")
    beamtimes(tools).start(RE.md, 319622)  # no wavelength
    if source == "RE.md":
        RE.md.update(stale)
        (start,) = start_docs(RE, bp.count([]))
        assert all(start[key] is None for key in stale)
    else:
        with pytest.raises(BeamtimeRoutingError, match="differs from the beamtime"):
            start_docs(RE, bp.count([], md=stale))
