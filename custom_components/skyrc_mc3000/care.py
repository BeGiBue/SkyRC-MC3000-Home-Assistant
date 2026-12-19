"""One shared local appointment for charger care, independent of Bluetooth."""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from uuid import uuid4

from homeassistant.const import EVENT_CORE_CONFIG_UPDATE
from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later, async_track_point_in_utc_time
from homeassistant.util import dt as dt_util

from . import rules
from .const import DOMAIN, EVENT_REMINDER

DEFAULTS = {
    "eneloop": {"test": 365, "charges": 20},
    "nimh": {"test": 365, "charges": 10},
    "nicd": {"test": 365, "charges": 10},
    "nizn": {"test": 365, "idle": 90},
    "liion": {"test": 365, "idle": 180},
    "lihv": {"test": 365, "idle": 90},
    "lifepo4": {"test": 365, "idle": 180},
    "lto": {"test": 730, "idle": 365},
    "naion": {"test": 365, "idle": 180},
    "ram": {"idle": 180},
}
BY_CHEM = {code: name for name, (_, code) in rules.CHEM_BY_NAME.items()}
LEGACY = {"test": ("test_due_days", 365), "idle": ("li_idle_days", 180), "charges": ("ni_refresh_after", 10)}
RANGES = {"test": (30, 1825), "idle": (7, 730), "charges": (1, 100)}
HEALTH_LABELS = {"retire": "Ausmustern empfohlen", "check": "Nachprüfung empfohlen",
                 "limited": "Eingeschränkt verwendbar"}
LABELS = {**HEALTH_LABELS, "test": "Kapazitätstest", "idle": "Lagerung prüfen",
          "weak": "Akkuzustand prüfen"}


def intervals(settings):
    """Old stores include all defaults. Only non-default values identify overrides."""
    result = {k: v.copy() for k, v in DEFAULTS.items()}
    for chem, row in result.items():
        for field in row:
            key, default = LEGACY[field]
            if field == "idle" and chem in ("ram", "nizn"):
                continue
            if settings.get(key, default) != default:
                row[field] = settings[key]
        row.update(settings.get("care_intervals", {}).get(chem, {}))
    return result


def validated(value):
    if not isinstance(value, dict) or set(value) != set(DEFAULTS):
        raise ValueError("Unvollständige Pflegeeinstellungen.")
    for chem, row in value.items():
        if not isinstance(row, dict) or set(row) != set(DEFAULTS[chem]):
            raise ValueError("Ungültige Pflegeart.")
        for field, number in row.items():
            low, high = RANGES[field]
            if type(number) is not int or (number != 0 and not low <= number <= high):
                raise ValueError(f"{rules.CHEM_LABEL[chem]}: 0 oder {low} bis {high} eingeben.")
    return {k: v.copy() for k, v in value.items()}


def appointment(day, clock, zone):
    # First occurrence in autumn. A nonexistent spring time moves forward
    # by the DST gap when converted to UTC.
    return datetime.combine(day, time.fromisoformat(clock), zone).astimezone(timezone.utc)


def summary(due, t=None):
    """Push text; t translates the short form (the long form is translated in _send)."""
    t = t or (lambda text, **args: text.format(**args))
    if len(due) <= 8:
        return "\n".join(x["text"] for x in due)
    cells = {x["cell"] for x in due if x.get("cell")}
    counts = Counter(x.get("level", x["kind"]) for x in due)
    lines = [t("{n} Hinweise · {count} verschiedene Akkus mit Nummer", n=len(due), count=len(cells))]
    lines.extend(f"{t(label)}: {counts[k]}" for k, label in LABELS.items() if counts[k])
    return "\n".join([*lines, t("Alle Hinweise im Tab „Erinnerungen“.")])


class Care:
    def __init__(self, manager):
        self.mgr = manager
        self.hass = manager.hass
        self.cancel = None
        self.later_check = None
        self.listeners = []

    @property
    def state(self):
        return self.mgr.data["care"]

    @property
    def clock(self):
        return self.mgr.data["settings"]["care_time"]

    def start(self):
        self.listeners = [
            self.hass.bus.async_listen("mobile_app_notification_action", self.action),
            self.hass.bus.async_listen(EVENT_CORE_CONFIG_UPDATE, self.schedule),
        ]
        self.schedule()

    def changed(self):
        """Something changed: look at the sent summaries within 30 s (at most twice a minute)."""
        if self.later_check or self.mgr.closed or not self.state.get("pushes"):
            return

        @callback
        def _check(_now):
            self.later_check = None
            if not self.mgr.closed and self._clear_done_pushes():
                self.mgr.save()

        self.later_check = async_call_later(self.hass, 30, _check)

    def stop(self):
        if self.later_check:
            self.later_check()
            self.later_check = None
        for unsubscribe in self.listeners:
            unsubscribe()
        self.listeners.clear()
        if self.cancel:
            self.cancel()
            self.cancel = None

    @callback
    def schedule(self, event=None):
        if not self.listeners or self.mgr.closed:
            return
        if self.cancel:
            self.cancel()
        now = dt_util.now()
        day = now.date()
        when = appointment(day, self.clock, now.tzinfo)
        if when <= now.astimezone(timezone.utc) or self.state.get("processed") == day.isoformat():
            when = appointment(day + timedelta(days=1), self.clock, now.tzinfo)
        self.cancel = async_track_point_in_utc_time(self.hass, self.tick, when)

    @callback
    def tick(self, scheduled):
        if self.mgr.closed:
            return
        self.cancel = None
        try:
            now = dt_util.now()
            if scheduled == appointment(now.date(), self.clock, now.tzinfo):
                self.dispatch(now)
        finally:
            self.schedule()

    def panel(self):
        reminders = self.mgr.reminders()
        for item in reminders:
            item["until"] = self.state.get("later", {}).get(item["key"])
        pause = self.state.get("pause")
        if pause and pause < dt_util.now().date().isoformat():
            pause = None
        return {"reminders": reminders, "pause": pause,
                "clock": self.clock, "revision": self.state.get("revision", "")}

    def change(self, days, key=None):
        today = dt_util.now().date()
        state = self.state
        if type(days) is not int or days not in (0, 1, 7):
            raise ValueError("Ungültige Frist.")
        if key is not None:
            if days not in (1, 7) or not any(x["key"] == key for x in self.mgr.reminders()):
                raise ValueError("Dieser Hinweis ist nicht mehr offen.")
            state.setdefault("later", {})[key] = (today + timedelta(days=days)).isoformat()
        else:
            if not days:
                state.pop("pause", None)
            else:
                start = today
                if days == 7 and state.get("pause"):
                    start = max(start, date.fromisoformat(state["pause"]))
                state["pause"] = (start + timedelta(days=days)).isoformat()
            # Unpause or expiry must also release recently sent items.
            state["resume"] = True
            state.pop("token", None)
        state["revision"] = uuid4().hex
        self.mgr.save()

    def done(self, key):
        if not any(x["key"] == key for x in self.mgr.reminders()):
            raise ValueError("Dieser Hinweis ist nicht mehr offen.")
        self.mgr.reminder_done(key)
        self.state.get("later", {}).pop(key, None)
        self._clear_done_pushes()
        self.state["revision"] = uuid4().hex
        self.mgr.save()

    def _clear_done_pushes(self):
        """Remove the summary on phones and at the bell once all of its reminders are deleted."""
        open_keys = {x["key"] for x in self.mgr.reminders()}
        busy = set(self.mgr.active_cells())  # a battery in use keeps its notice
        keep = []
        pushes = self.state.get("pushes")
        for push in pushes if isinstance(pushes, list) else []:
            if not isinstance(push, dict) or not isinstance(push.get("tag"), str):
                continue
            keys = [k for k in push.get("keys") or [] if isinstance(k, str)] if isinstance(push.get("keys"), list) else []
            if any(k in open_keys or k.partition(":")[2] in busy for k in keys):
                keep.append(push)
            else:
                self.mgr._dismiss_bell(push["tag"])
                self.mgr._clear_push(push["tag"], "reminder_targets")
        changed = keep != pushes
        self.state["pushes"] = keep
        return changed

    @callback
    def action(self, event):
        token = self.state.get("token")
        if not token or self.mgr.closed:
            return
        for days in (1, 7):
            if event.data.get("action") == f"MC3000_CARE_{token}_{days}":
                self.change(days)
                return

    def dispatch(self, now):
        today = now.date()
        stamp = today.isoformat()
        state = self.state
        if state.get("processed") == stamp:
            return
        state["processed"] = stamp
        state.pop("token", None)
        self._clear_done_pushes()  # notices that went away on their own
        self.mgr.save()
        if state.get("pause", "") > stamp:
            return
        state.pop("pause", None)
        resume = state.pop("resume", False)
        sent = self.mgr.data["reminder_sent"]
        later = state.setdefault("later", {})
        due = []
        for item in self.mgr.reminders():
            key = item["key"]
            if key in later:
                if later[key] > stamp:
                    continue
                del later[key]
            elif not resume and key in sent:
                previous = datetime.fromtimestamp(sent[key], now.tzinfo).date()
                if (today - previous).days < 7:
                    continue
            due.append(item)
        state["revision"] = uuid4().hex
        if not due:
            return
        token = uuid4().hex
        for item in due:
            self.hass.bus.async_fire(EVENT_REMINDER, {"entry_id": self.mgr.entry_id, **item})
        actions = [{"action": f"MC3000_CARE_{token}_{days}", "title": title}
                   for days, title in ((1, "Morgen erinnern"), (7, "7 Tage pausieren"))]
        targets = self.mgr.data["settings"]["reminder_targets"]
        tag = f"{DOMAIN}_care_{token}"
        if self.mgr._send("Akkupflege", summary(due, self.mgr.t), list(dict.fromkeys(targets)), actions,
                          urgent=False, tag=tag):
            state["token"] = token
            # remembered until every reminder in it is deleted; then the message goes too
            pushes = state.get("pushes") if isinstance(state.get("pushes"), list) else []
            state["pushes"] = pushes
            pushes.append({"tag": tag, "keys": [item["key"] for item in due]})
            del pushes[:-20]
            for item in due:
                sent[item["key"]] = now.timestamp()
        else:
            # Retry even if a short snooze overrode a recent delivery.
            for item in due:
                sent.pop(item["key"], None)
