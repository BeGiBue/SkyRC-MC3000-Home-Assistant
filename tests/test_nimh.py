"""Simulated NiMH curves, no charger or notifications."""
from time import time
from unittest.mock import patch
import pytest

from custom_components.skyrc_mc3000 import nimh, protocol as p
from .test_integration import setup, _custom  # noqa: F401


def run(end=60, ma=1000, test=False):
    log = [[60*i, 1200+4*i, ma, round(i*ma/60), 1] for i in range(end)]
    if test:
        log = [[-120, 1440, 1000, 2000, 1], [-60, 1100, 500, 1900, 2]] + log
    log += [[end*60, 1450, 0, 1000, 4]]*2
    return dict(log=log, charge_ma=ma, capacity_mah=1900, action="test" if test else "charge", ts=end)


def test_reference_and_limits():
    ref = nimh.reference("AA01", run(test=True))
    assert ref and nimh.match(ref, 1320, 1300) == 500
    assert nimh.reference("AA01", dict(run(), action="test")) is None
    assert nimh.reference("AA01", dict(run(), log=run()["log"][:-2])) is None
    assert nimh.estimate([ref]*2, "AA01", 1000, 1900, 1320, 1300) is None
    assert nimh.estimate([ref]*3, "AA01", 1000, 1900, 1320, 1300) == pytest.approx(30)
    assert nimh.estimate([ref]*3, "AA01", 700, 1900, 1320, 1300) is None
    assert nimh.estimate([ref]*3, "AA01", 1000, 1900, 1500, 1480) is None
    flat = run()
    for row in flat["log"]:
        row[1] = 1320
    assert nimh.match(nimh.reference("AA01", flat), 1320, 1320) is None


def test_weights_and_spread():
    group = [nimh.reference("peer", run())]*10
    own = nimh.reference("own", run(64))
    def predict(refs):
        return nimh.estimate(refs, "own", 1000, 1900, 1320, 1300)
    assert predict(group) < predict(group+[own]*3) < predict(group+[own]*5)
    assert predict([own]*2+[nimh.reference("peer", run(90))]) is None
    assert predict([own]*5+group) > 32
    assert predict([own]*3) > 33


async def test_live_forecast(hass, setup):
    mgr = setup.runtime_data
    mgr._task.cancel()  # the poll loop would replace the slot status
    mgr.create_series("AA", 3, 1, 1900)
    for code in ("AA01", "AA02", "AA03"):
        mgr._archive.append(code, "tests", run(test=True))
    await mgr._archive.flush()
    now = time()
    sess = dict(cell="AA01", model="AA", action="charge", started=now-1800,
                params=dict(charge_ma=1000, capacity_mah=2400), log=run()["log"][:31])
    mgr.data["sessions"][0] = sess
    mgr.statuses[0] = p.SlotStatus(0, 6, 0, 0, 1, 1800, 1320, 1000, 500, 23, 50, 0)
    with patch.object(mgr._archive, "read", wraps=mgr._archive.read) as reader:
        assert "approx_ts" not in mgr.forecast(0)
        mgr.predictor.update()
        await mgr.predictor.task
        result = mgr.forecast(0)
        assert abs(result["approx_ts"] - now - 1800) <= 150
        assert result["ts"] > result["approx_ts"]
        sess["log"] = run()["log"][:41]
        mgr.predictor.update()
        await mgr.predictor.task
        assert reader.call_count == 3
        assert abs(mgr.forecast(0)["approx_ts"] - now - 1800) <= 150
    sess["action"] = "test"
    mgr.predictor.update()
    assert "approx_ts" not in mgr.forecast(0)
    sess["dis_complete"] = True
    mgr.predictor.update()
    await mgr.predictor.task
    assert "approx_ts" in mgr.forecast(0)
    mgr.data["sessions"].clear()
    mgr.predictor.update()
    assert not mgr.predictor.groups and not mgr.predictor.results


async def test_parallel_completions_and_deletion(hass, setup):
    mgr = setup.runtime_data
    mgr._task.cancel()  # the poll loop would replace the slot status
    mgr.create_series("AA", 4, 1, 1900)
    sess = dict(cell="AA04", model="AA", action="charge", started=time()-1800,
                params=dict(charge_ma=1000, capacity_mah=2400), log=run()["log"][:31])
    mgr.data["sessions"][3] = sess
    mgr.statuses[3] = p.SlotStatus(3, 6, 0, 0, 1, 1800, 1320, 1000, 500, 23, 50, 0)
    for code in ("AA01", "AA02", "AA03"):
        mgr.predictor.update()
        await mgr.predictor.task
        assert "approx_ts" not in mgr.forecast(3)
        mgr._keep_curve(code, "charges", dict(sess, cell=code, log=run()["log"]),
                        mgr.data["cells"][code], time())
    mgr.predictor.update()
    await mgr.predictor.task
    assert "approx_ts" in mgr.forecast(3)
    mgr.delete_cells(["AA02"])
    assert "approx_ts" not in mgr.forecast(3)
    mgr.predictor.update()
    await mgr.predictor.task
    assert "approx_ts" not in mgr.forecast(3)
    mgr.data["sessions"].clear()
