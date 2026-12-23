"""1.9.0: cycle and break-in as capacity test, NiMH estimate from real findings."""
import time

import pytest

from custom_components.skyrc_mc3000 import health, nimh, protocol as p, rules as r

from .test_integration import _custom, setup  # noqa: F401 (fixtures)
from .test_nimh import run

C, D, REST, DONE = p.STATUS_CHARGE, p.STATUS_DISCHARGE, p.STATUS_PAUSE, p.STATUS_DONE


def _st(status, mah):
    return p.SlotStatus(0, 6, 4, 0, status, 0, 1300, 500, mah, 25, 50, 0)


def _play(mgr, monkeypatch, action, steps, code="AA01"):
    """Feed (minutes, status, mAh) readings of one run; minutes since the last one."""
    now = [time.time()]
    monkeypatch.setattr("custom_components.skyrc_mc3000.manager._now", lambda: now[0])
    mgr.save_cell(code, {})
    params = {"charge_ma": 1000, "discharge_ma": 400, "cycle_count": 3, "mode": 4,
              "cycle_mode": {("cycle", D): 2, ("breakin", C): 0}.get((action, steps[0][1]), 1)}
    mgr.data["sessions"][0] = {"cell": code, "model": "AA", "action": action, "started": now[0], "params": params}
    for minutes, status, mah in steps:
        now[0] += minutes * 60
        mgr._track(0, None, _st(status, mah))
    return mgr.data["cells"][code]


def _phase(status, *amounts):
    return [(1, status, mah) for mah in amounts]


CYCLE = [*_phase(C, 10, 900), *_phase(REST, 900), *_phase(D, 5, 800, 1700), *_phase(REST, 1700),
         *_phase(C, 10, 1900), *_phase(REST, 1900), *_phase(D, 5, 900, 1650), *_phase(REST, 1650),
         *_phase(C, 10, 1800), *_phase(DONE, 1800)]


async def test_cycle_counts_with_its_last_discharge(hass, setup, monkeypatch):
    mgr = setup.runtime_data
    cell = _play(mgr, monkeypatch, "cycle", CYCLE)
    test = cell["tests"][-1]
    assert (test["mah"], test["source"]) == (1650, "cycle")  # the last one, not the largest
    assert cell["history"][-1]["discharged_mah"] == 1650 and cell["charges_since_test"] == 0
    assert "Test: " in mgr.banners[-1]["text"]
    assert test["conditions"]["temp_c"] == 25
    # no confirmation between different programs, not even with an old test without settings
    for other in ({"mah": 1}, {"conditions": test["conditions"]}, {**test, "source": "breakin"}):
        assert health.compare([other, test]) == health.compare([test, other]) == "settings"
    assert health.compare([test, test]) != "settings"


async def test_breakin_counts_the_discharge_after_the_charge(hass, setup, monkeypatch):
    mgr = setup.runtime_data
    first = _phase(D, 5, 1000, 1950)  # remainder of a fuller cell, larger than the real one
    second = [*_phase(REST, 1950), *_phase(C, 10, 3000), *_phase(REST, 3000), *_phase(D, 5, 1000, 1880)]
    cell = _play(mgr, monkeypatch, "breakin", [*first, *second, *_phase(DONE, 1880)])
    assert (cell["tests"][-1]["mah"], cell["tests"][-1]["source"]) == (1880, "breakin")


@pytest.mark.parametrize("steps", [
    [*_phase(D, 5, 1000, 1950), *_phase(REST, 1950), *_phase(C, 10, 3000), *_phase(DONE, 3000)],  # only the remainder
    [*_phase(C, 10, 900), *_phase(D, 5, 1700), (60, C, 500), *_phase(DONE, 1800)],  # end not seen
    [*_phase(C, 10, 900), *_phase(REST, 900), (1, D, 900), (1.2, C, 10), *_phase(DONE, 1800)],  # stray reading
    [*_phase(C, 10, 900), *_phase(REST, 900), (1, D, 900), (0.1, D, 900), (0.1, C, 10), *_phase(DONE, 1800)],
])
async def test_unsafe_discharge_does_not_count(hass, setup, monkeypatch, steps):
    cell = _play(setup.runtime_data, monkeypatch, "cycle", steps)
    assert not cell.get("tests") and cell["history"][-1]["result"] == "done"
    assert cell["charges_since_test"] == 1
    assert setup.runtime_data.banners[-1]["text"].endswith("ist fertig. Kapazität nicht sicher gemessen.")
    assert "Ende der Entladung" in cell["history"][-1]["note"]


async def test_missed_steps_do_not_mix_two_discharges(hass, setup, monkeypatch):
    """Home Assistant was away from one discharge into the next."""
    steps = [*_phase(C, 10, 900), *_phase(REST, 900), *_phase(D, 5, 1900), (300, D, 300), *_phase(D, 900, 1600),
             *_phase(REST, 1600), *_phase(C, 10, 1800), *_phase(DONE, 1800)]
    assert _play(setup.runtime_data, monkeypatch, "cycle", steps)["tests"][-1]["mah"] == 1600


@pytest.mark.parametrize("action", ["test", "cycle", "breakin"])
async def test_full_cell_ends_the_first_charge_at_once(hass, setup, monkeypatch, action):
    steps = [(0.1, C, 5), *_phase(REST, 5), *_phase(D, 5, 1000, 1700), *_phase(C, 10, 1800), *_phase(DONE, 1800)]
    assert _play(setup.runtime_data, monkeypatch, action, steps)["tests"][-1]["mah"] == 1700


async def test_capacity_test_ignores_the_old_counter(hass, setup, monkeypatch):
    mgr = setup.runtime_data
    steps = [*_phase(C, 10, 2076), *_phase(REST, 2076), *_phase(D, 2076, 20, 1000, 1700), *_phase(REST, 1700),
             *_phase(C, 10, 1800), *_phase(DONE, 1800)]
    cell = _play(mgr, monkeypatch, "test", steps)
    assert cell["tests"][-1]["mah"] == cell["history"][-1]["discharged_mah"] == 1700
    # a dead cell is empty at once: still a result, as before
    steps = [*_phase(C, 10, 200), (0.1, D, 3), (0.1, C, 10), *_phase(C, 190), *_phase(DONE, 200)]
    assert _play(mgr, monkeypatch, "test", steps, "AA02")["tests"][-1]["mah"] == 3
    # one wrong reading, then away until the last charge: half a discharge is no result
    steps = [*_phase(C, 10, 900), *_phase(D, 5, 400, 800), (0.1, REST, 801), *_phase(D, 810), (60, C, 100), *_phase(DONE, 1800)]
    assert not _play(mgr, monkeypatch, "test", steps, "AA03").get("tests")


async def test_stale_counter_at_the_start_of_a_discharge(hass, setup, monkeypatch):
    """The first reading may still show what was charged."""
    steps = [*_phase(D, 5, 1000), *_phase(C, 10, 3000), *_phase(D, 3000, 20, 1000, 1880), *_phase(DONE, 1880)]
    assert _play(setup.runtime_data, monkeypatch, "breakin", steps)["tests"][-1]["mah"] == 1880


@pytest.mark.parametrize("wrong", [C, REST])
async def test_wrong_status_in_the_middle(hass, setup, monkeypatch, wrong):
    """One wrong reading must not turn half a discharge into a result."""
    head = [*_phase(C, 10, 900), *_phase(REST, 900), *_phase(D, 5, 400, 800), (0.1, wrong, 801)]
    cell = _play(setup.runtime_data, monkeypatch, "cycle", [*head, *_phase(D, 810, 1700), *_phase(DONE, 1700)])
    assert cell["tests"][-1]["mah"] == 1700
    cell = _play(setup.runtime_data, monkeypatch, "cycle", [*head, *_phase(D, 810), (60, C, 100), *_phase(DONE, 1800)], "AA02")
    assert not cell.get("tests")


async def test_wrong_charge_reading_in_the_first_discharge(hass, setup, monkeypatch):
    """The remainder of an unknown cell never becomes a full test."""
    steps = [*_phase(D, 5, 200), (0.1, C, 201), *_phase(D, 210, 400), *_phase(C, 10, 1800), *_phase(DONE, 1800)]
    assert not _play(setup.runtime_data, monkeypatch, "cycle", steps).get("tests")


async def test_no_resume_after_a_gap(hass, setup, monkeypatch):
    """Away for the rest: a later discharge is not the earlier one going on."""
    steps = [*_phase(C, 10, 900), *_phase(D, 5, 1000, 1500), *_phase(REST, 1500), (300, D, 1600), (0.1, C, 10),
             *_phase(C, 900), *_phase(DONE, 1800)]
    assert _play(setup.runtime_data, monkeypatch, "cycle", steps)["tests"][-1]["mah"] == 1500


async def test_long_programs_keep_no_curve_but_their_rules(hass, setup, monkeypatch):
    mgr = setup.runtime_data
    for action, kept in (("cycle", False), ("test", True)):
        monkeypatch.setattr(mgr, "_keep_curve", lambda *a, action=action: kept_for.append(action))
        kept_for = []
        _play(mgr, monkeypatch, action, CYCLE)
        assert bool(kept_for) is kept
    mgr.data["sessions"].clear()
    monkeypatch.undo()
    from .test_integration import _poll
    await _poll(hass, setup)
    await mgr.start([{"slot": 0, "cell": "AA01"}], "cycle")
    assert mgr.data["sessions"][0]["test_factors"]["capacity_cut_factor"]


async def test_stray_discharge_during_the_next_charge(hass, setup, monkeypatch):
    steps = [*_phase(C, 10, 900), *_phase(D, 5, 1000, 1700), *_phase(REST, 1700), *_phase(C, 10, 1750),
             (0.1, D, 1760), *_phase(C, 1770), *_phase(DONE, 1800)]
    assert _play(setup.runtime_data, monkeypatch, "cycle", steps)["tests"][-1]["mah"] == 1700


def test_which_runs_measure():
    assert [r.measures("cycle", {"cycle_mode": m, "cycle_count": 1}) for m in range(4)] == [True, True, False, True]
    assert r.measures("cycle", {"cycle_mode": 2, "cycle_count": 2})
    assert r.measures("breakin", {"cycle_mode": 0}) and r.measures("breakin", {"cycle_mode": 1})
    assert r.measures("test", {}) and not r.measures("charge", {}) and not r.measures("discharge", {})


async def test_stopped_cycle_is_no_test(hass, setup, monkeypatch):
    cell = _play(setup.runtime_data, monkeypatch, "cycle", [*CYCLE[:-2], (1, p.STATUS_STANDBY, 0)])
    assert not cell.get("tests") and cell["history"][-1]["result"] == "aborted"


async def test_capacity_test_keeps_its_rules(hass, setup, monkeypatch):
    steps = [*_phase(C, 10, 900), *_phase(REST, 900), *_phase(D, 5, 800, 1700), *_phase(REST, 1700),
             *_phase(C, 10, 1900), *_phase(DONE, 1900)]
    test = _play(setup.runtime_data, monkeypatch, "test", steps)["tests"][-1]
    assert test["mah"] == 1700 and "source" not in test


def test_thinned_curve_is_a_reference():
    """Tests of ten hours keep a sample every six minutes."""
    long = run(130, test=True)
    head, charge, done = long["log"][:2], long["log"][2:-2], long["log"][-2:]
    thin = dict(long, log=head + charge[::7] + done)
    assert nimh.reference("AA01", thin)
    assert nimh.reference("AA01", dict(long, log=head + charge[::20] + done)) is None


def test_estimate_after_the_measured_discharge():
    ref = nimh.reference("AA01", run(test=True))
    assert ref.factor == pytest.approx(1000 / 1900)
    refs = [ref] * 3
    assert nimh.after_test(refs, 1000, 1900, 400) == pytest.approx(36)
    assert nimh.after_test(refs[:2], 1000, 1900, 400) is None
    assert nimh.after_test(refs, 700, 1900, 400) is None  # other current
    assert nimh.after_test(refs, 1000, 1900, 1100) is None  # already longer than expected
    assert nimh.reference("AA01", run()).factor is None


@pytest.mark.parametrize("samples,shown", [(21, False), (50, True)])  # 40 and 10 minutes left
async def test_plain_charge_waits_for_the_last_half_hour(hass, setup, samples, shown):
    mgr = setup.runtime_data
    mgr._task.cancel()  # the poll loop would replace the slot status
    mgr.create_series("AA", 3, 1, 1900)
    for code in ("AA01", "AA02", "AA03"):
        mgr._archive.append(code, "tests", run(test=True))
    now, log = time.time(), run()["log"][:samples]
    since = now - log[-1][0]
    sess = mgr.data["sessions"][0] = dict(
        cell="AA01", model="AA", action="charge", started=since, phase_since=since, log=log,
        params=dict(charge_ma=1000, capacity_mah=2400))
    mgr.statuses[0] = p.SlotStatus(0, 6, 0, 0, 1, 0, log[-1][1], 1000, log[-1][3], 23, 50, 0)
    mgr.predictor.update()
    await mgr.predictor.task
    assert ("approx_ts" in mgr.forecast(0)) is shown
    # a moment without current changes nothing, another current for long does
    if shown:
        for end, still in ((-1, True), (-12, False)):
            sess["log"] = [[*row[:2], 100 if i >= len(log) + end else row[2], *row[3:]] for i, row in enumerate(log)]
            mgr.predictor.update()
            if mgr.predictor.task:
                await mgr.predictor.task
            assert ("approx_ts" in mgr.forecast(0)) is still
        sess["log"] = log
    # the last charge of a test knows its capacity: shown early
    sess.update(action="test", dis_complete=True, max_dis=1900)
    mgr.predictor.results.clear()
    mgr.predictor.update()
    await mgr.predictor.task
    assert abs(mgr.predictor.results[0][2] - since - 3600) < 5
    # the old counter of the charge before is not the capacity
    sess.update(dis_last=1900, max_dis=2500)
    mgr.predictor.results.clear()
    mgr.predictor.update()
    await mgr.predictor.task
    assert abs(mgr.predictor.results[0][2] - since - 3600) < 5
    # start of the charge not seen: the counter helps; counter behind: the time does
    for phase_since, counted in ((log[-1][0] + since - 60, log[-1][3]), (since, 1)):
        sess.update(phase_since=phase_since, log=[*log[:-1], [*log[-1][:3], counted, log[-1][4]]])
        mgr.predictor.results.clear()
        mgr.predictor.update()
        await mgr.predictor.task
        assert abs(mgr.predictor.results[0][2] - since - 3600) < 5
    mgr.data["sessions"].clear()
