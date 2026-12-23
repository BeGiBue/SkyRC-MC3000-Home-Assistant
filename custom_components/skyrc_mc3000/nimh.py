"""Optional NiMH finish estimate. Never used to control the charger."""
from __future__ import annotations

import asyncio
from array import array
from bisect import bisect_right
from dataclasses import dataclass
import logging
from statistics import median

from . import protocol as p
from . import rules as r
from .archive import LIMITS

_LOGGER = logging.getLogger(__name__)
WINDOW = 300  # seconds of voltage history
CURRENT_TOLERANCE = 0.10
VOLTAGE_TOLERANCE = 10  # mV
MAX_GAP = 300  # seconds between live samples
ARCHIVE_GAP = 900  # stored curves are thinned out to 150 points per run
LIVE_ROWS = 60  # plenty for the last ten minutes at one sample every 30 s
SHOW_MINUTES = 30  # earlier estimates of a plain charge are too often wrong (#4)


@dataclass(frozen=True)
class Reference:
    code: str
    timestamp: int
    current: int
    capacity: int
    points: array  # voltage, voltage five minutes earlier, remaining mAh
    factor: float | None = None  # test: charge from empty / measured discharge


def reference(code, run):
    """Extract just the final contiguous charge, excluding the DONE sample."""
    rows = run["log"]
    test = run["action"] == r.ACTION_TEST
    if not test and run["action"] not in (r.ACTION_CHARGE, r.ACTION_FAST, r.ACTION_TURBO):
        return None
    if not rows or rows[-1][4] != p.STATUS_DONE:
        return None
    end = len(rows) - 1
    while end and rows[end-1][4] == p.STATUS_DONE:
        end -= 1
    start = end
    while start and rows[start - 1][4] == p.STATUS_CHARGE:
        start -= 1
    if test and not any(row[4] == p.STATUS_DISCHARGE for row in rows[:start]):
        return None
    charge = rows[start:end]
    current = int(run["charge_ma"])
    capacity = int(run["capacity_mah"])
    if len(charge) < 4 or min(current, capacity) <= 0:
        return None
    times = [row[0] for row in charge]
    if any(not 0 < b - a <= ARCHIVE_GAP for a, b in zip(times, times[1:])):
        return None
    if not 0 <= rows[end][0] - times[-1] <= ARCHIVE_GAP:
        return None
    points = array("i")
    for t, mv, ma, _, _ in charge:
        j = bisect_right(times, t - WINDOW) - 1
        if j < 0 or abs(ma-current) > current * CURRENT_TOLERANCE:
            continue
        a, b = charge[j], charge[j+1]
        earlier = a[1] + (b[1]-a[1]) * (t-WINDOW-a[0]) / (b[0]-a[0])
        remaining = round((rows[end][0]-t) * current / 3600)
        if remaining > 0 and min(mv, earlier) > 0:
            points.extend((mv, round(earlier), remaining))
    if points:
        factor = None
        if test:
            out = max(row[3] for row in rows[:start] if row[4] == p.STATUS_DISCHARGE)
            factor = (rows[end][0] - times[0]) * current / 3600 / out if out > 0 else None
        return Reference(code, int(run["ts"]), current, capacity, points, factor)
    return None


def match(ref, mv, earlier):
    """Reject ambiguous flat portions instead of assuming a unique voltage."""
    candidates = []
    points = ref.points
    for i in range(0, len(points), 3):
        error = max(abs(points[i]-mv), abs(points[i+1]-earlier))
        if error <= VOLTAGE_TOLERANCE:
            candidates.append((error, points[i+2]))
    if not candidates:
        return None
    best = min(candidates)[0]
    amounts = [amount for error, amount in candidates if error <= best + 2]
    if max(amounts) - min(amounts) > ref.capacity * 0.15:
        return None
    return median(amounts)


def estimate(refs, code, current, capacity, mv, earlier):
    samples = []
    for ref in refs:
        if abs(ref.current-current) > CURRENT_TOLERANCE * max(ref.current, current):
            continue
        amount = match(ref, mv, earlier)
        if amount is not None:
            minutes = amount * capacity / ref.capacity * 60 / current
            samples.append((ref.timestamp, ref.code == code, minutes))
    if len(samples) < 3:
        return None
    samples.sort(reverse=True)
    own = [s for s in samples if s[1]]

    def weighted(rows):
        # Recent runs count more, without a calendar expiry.
        weights = [1 / (1 + i/5) for i in range(len(rows))]
        return sum(row[2]*w for row, w in zip(rows, weights)) / sum(weights)

    relevant = own if len(own) >= 5 else samples
    center = median(s[2] for s in relevant)
    tolerance = max(5, center * 0.20)
    if sum(abs(s[2]-center) <= tolerance for s in relevant) < max(3, len(relevant)*0.8):
        return None
    good = [s for s in samples if abs(s[2]-center) <= tolerance]
    own = [s for s in good if s[1]]
    others = [s for s in good if not s[1]]
    if len(own) < 3 or not others:
        return weighted(good)
    personal = 0.75 if len(own) >= 5 else 0.5
    return personal * weighted(own) + (1-personal) * weighted(others)


def after_test(refs, current, discharged, charged):
    """Minutes left in the last charge of a test: the cell was just measured
    from full to empty, so only the charge losses of its type are missing."""
    factors = [ref.factor for ref in refs
               if ref.factor and abs(ref.current-current) <= CURRENT_TOLERANCE * max(ref.current, current)]
    if len(factors) < 3 or discharged <= 0:
        return None
    minutes = (median(factors) * discharged - charged) * 60 / current
    return minutes if minutes > 0 else None


class Predictor:
    """One background reader. Share compact references between active slots."""

    def __init__(self, manager):
        self.manager = manager
        self.task = None
        self.groups = {}
        self.results = {}

    def invalidate(self, model):
        """Discard changed groups and prevent stale in-flight reads from winning."""
        self.groups.pop(model, None)
        for slot, (session, _, _) in list(self.results.items()):
            if session["model"] == model:
                del self.results[slot]
        if self.task and not self.task.done():
            self.task.cancel()

    def update(self):
        mgr = self.manager
        if mgr.closed or self.task and not self.task.done():
            return
        jobs = {}
        for slot, session in mgr.data["sessions"].items():
            model = r.MODELS.get(session.get("model"))
            code = session.get("cell")
            cell = mgr.data["cells"].get(code)
            status = mgr.statuses.get(slot)
            if (not model or model.chemistry != "ni" or not cell or cell["model"] != session["model"]
                    or not status or status.status != p.STATUS_CHARGE or session.get("stop_pending")
                    or session["action"] == r.ACTION_TEST and not session.get("dis_complete")):
                continue
            current = session.get("params", {}).get("charge_ma")
            if not current or not session.get("log"):
                continue
            # The charger pauses the current for moments. Leave such samples
            # out; with a lasting other current nothing recent remains.
            end = session["log"][-1][0]
            log = [row for row in session["log"][-LIVE_ROWS:]
                   if row[4] != p.STATUS_CHARGE or abs(row[2]-current) <= current * CURRENT_TOLERANCE]
            if not log or end - log[-1][0] > MAX_GAP:
                continue
            last = log[-1][0]
            previous = last
            for t, mv, _, _, phase in reversed(log):
                if previous - t > MAX_GAP:
                    break
                previous = t
                if phase != p.STATUS_CHARGE or last-t > WINDOW+MAX_GAP:
                    break
                if last-t >= WINDOW:
                    measured = None
                    if session["action"] == r.ACTION_TEST:
                        # time counts like in the references; the charger's own
                        # counter covers a start that was not seen
                        since = session["started"] + last - session.get("phase_since", session["started"] + last)
                        measured = (current, session.get("dis_last") or session.get("max_dis", 0), max(since * current / 3600, log[-1][3]))
                    jobs[slot] = (session, last, (code, current, cell.get("capacity_mah") or model.default_mah, log[-1][1], mv),
                                  measured)
                    break
        for slot, (session, last, _) in list(self.results.items()):
            if slot not in jobs or jobs[slot][0] is not session:
                del self.results[slot]
            elif jobs[slot][1] == last:
                del jobs[slot]
        active = {s["model"] for s in mgr.data["sessions"].values()}
        for key in list(self.groups):
            if key not in active:
                del self.groups[key]
        if jobs:
            self.task = mgr.hass.async_create_task(self._compute(jobs))

    async def _read(self, model):
        mgr = self.manager
        refs = []
        archive = mgr._archive
        for code, cell in list(mgr.data["cells"].items()):
            if cell["model"] != model:
                continue
            try:
                if archive:
                    async with archive.lock:
                        token = archive.state["index"].get(code)
                        saved = await archive.read(token) if token else {}
                        pending = archive.state["pending"].get(code, {})
                else:
                    saved, pending = (mgr._legacy_curves or {}).get(code, {}), {}
                for kind, limit in LIMITS.items():
                    runs = saved.get(kind, []) + pending.get(kind, [])
                    seen = set()
                    for run in reversed(runs):
                        identity = run.get("_id") or run["ts"]
                        if identity in seen:
                            continue
                        if len(seen) >= limit:
                            break
                        seen.add(identity)
                        ref = reference(code, run)
                        if ref:
                            refs.append(ref)
            except Exception:
                _LOGGER.debug("Skipping unavailable NiMH reference", exc_info=True)
            await asyncio.sleep(0)
        return refs

    async def _compute(self, jobs):
        mgr = self.manager
        for slot, (session, last, args, measured) in jobs.items():
            model = session["model"]
            if model not in self.groups:
                self.groups[model] = await self._read(model)
            minutes = after_test(self.groups[model], *measured) if measured else None
            if not minutes:
                minutes = await mgr.hass.async_add_executor_job(estimate, self.groups[model], *args)
                if minutes and round(minutes) > SHOW_MINUTES:
                    minutes = None
            if mgr.data["sessions"].get(slot) is session:
                ts = session["started"] + last + minutes*60 if minutes else None
                self.results[slot] = (session, last, ts)
