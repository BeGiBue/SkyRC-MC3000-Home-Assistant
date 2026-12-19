"""Care scheduling uses the Home Assistant clock, never a live charger."""
from datetime import date, datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.skyrc_mc3000 import care
from custom_components.skyrc_mc3000.const import DOMAIN
from .test_integration import setup, _custom, _restart  # noqa: F401

ZONE = ZoneInfo("Europe/Berlin")


def test_intervals_and_calendar():
    defaults = care.intervals({"ni_refresh_after":10, "test_due_days":365, "li_idle_days":180})
    assert defaults["eneloop"] == {"test":365, "charges":20}
    assert defaults["ram"] == {"idle":180}
    assert defaults["lto"] == {"idle":365, "test":730}
    custom = care.intervals({"ni_refresh_after":13,"li_idle_days":99,"test_due_days":200})
    assert custom["eneloop"]["charges"] == 13 and custom["nicd"]["charges"] == 13
    assert custom["liion"] == {"idle":99,"test":200}
    assert custom["nizn"]["idle"] == 90
    assert care.validated(custom) == custom
    custom["ram"]["test"] = 1
    with pytest.raises(ValueError):
        care.validated(custom)
    for day, hours in [(date(2026,3,28),167),(date(2026,10,24),169)]:
        assert care.appointment(day+timedelta(days=7),"19:00",ZONE)-care.appointment(day,"19:00",ZONE) == timedelta(hours=hours)
    spring = care.appointment(date(2026,3,29),"02:30",ZONE)
    assert spring.astimezone(ZONE).hour == 3
    assert care.appointment(date(2026,10,25),"02:30",ZONE).astimezone(ZONE).fold == 0


async def test_time_and_intervals(hass, setup):
    mgr = setup.runtime_data
    mgr.save_cell("AA01", {})
    cell = mgr.data["cells"]["AA01"]
    cell["charges_since_test"] = 19
    assert not mgr.reminders()
    cell["charges_since_test"] = 20
    cell["created"] = 1
    assert len(mgr.reminders()) == 1
    values = care.intervals({})
    values["eneloop"]["test"] = 0
    with patch("custom_components.skyrc_mc3000.care.async_track_point_in_utc_time") as timer:
        mgr.save_config(None, {"care_time":"17:42", "care_intervals":values})
        when = timer.call_args.args[2].astimezone(care.dt_util.now().tzinfo)
        assert (when.hour,when.minute) == (17,42)
    assert mgr.next_due(cell)["test_ts"] is None
    assert mgr.cells_index()["AA01"]["suggest"] == "test"
    values["eneloop"]["charges"] = 0
    mgr.save_config(None, {"care_intervals":values})
    assert not mgr.reminders() and mgr.cells_index()["AA01"]["suggest"] == "charge"
    with pytest.raises(ValueError):
        mgr.save_config(None, {"care_time":"26:30"})
    values["eneloop"]["test"] = -1
    with pytest.raises(ValueError):
        mgr.save_config(None, {"care_intervals":values})
    assert not mgr.reminders()


async def test_pause_all_restart_and_expiry(hass, setup):
    mgr = setup.runtime_data
    first = async_mock_service(hass,"notify","mobile_app_test")
    second = async_mock_service(hass,"notify","other")
    immediate = async_mock_service(hass,"notify","direct")
    mgr.save_config(None, {"reminder_targets":["mobile_app_test","other","other"], "notify_targets":["direct"]})
    mgr.create_series("AA",3,1,1900)
    mgr.data["cells"]["AA01"]["created"] = 1
    now = datetime.now(ZONE).replace(hour=19,minute=0,second=0,microsecond=0)
    mgr.care.dispatch(now)
    mgr.care.dispatch(now)
    await hass.async_block_till_done()
    assert len(first)==len(second)==1
    data = first[0].data["data"]
    assert "push" not in data and len(data["actions"])==2
    action = data["actions"][1]["action"]
    with patch.object(care.dt_util,"now",return_value=now):
        for _ in range(2):
            hass.bus.async_fire("mobile_app_notification_action", {"action":action})
        await hass.async_block_till_done()
    await _restart(hass, setup)
    mgr = setup.runtime_data
    assert mgr.care.panel()["pause"] == (now.date()+timedelta(days=7)).isoformat()
    mgr.data["cells"]["AA02"]["created"] = 1
    mgr.send_plain("Fehler","Verbindung")
    for day in range(1,7):
        mgr.care.dispatch(now+timedelta(days=day))
    await hass.async_block_till_done()
    assert len(immediate)==1 and len(first)==1
    mgr.delete_cells(["AA01"])
    mgr.care.dispatch(now+timedelta(days=7))
    await hass.async_block_till_done()
    # deleting AA01 removed the old summary from the phone (decision 19.12.2026)
    assert first[1].data["message"] == "clear_notification"
    first = [c for c in first if c.data["message"] != "clear_notification"]
    assert len(first)==len(second)==2
    assert "AA02" in first[-1].data["message"] and "AA01" not in first[-1].data["message"]
    assert not mgr.care.panel()["pause"]


async def test_individual_and_global(hass, setup, hass_ws_client):
    mgr = setup.runtime_data
    target = async_mock_service(hass,"notify","mobile_app_test")
    mgr.save_config(None, {"reminder_targets":["mobile_app_test"]})
    mgr.create_series("AA",2,1,1900)
    for c in mgr.data["cells"].values():
        c["created"]=1
    ws = await hass_ws_client(hass)
    now = care.dt_util.now()
    mgr.care.dispatch(now)
    await hass.async_block_till_done()
    async def change(i,days,revision,**extra):
        await ws.send_json(dict(id=i,type=f"{DOMAIN}/care_change",days=days,revision=revision,**extra))
        return await ws.receive_json()
    old = mgr.care.panel()["revision"]
    result = await change(1,1,old,key="test:AA01")
    assert result["success"]
    assert not (await change(2,7,old))["success"]
    mgr.care.dispatch(now+timedelta(days=1))
    await hass.async_block_till_done()
    assert len(target)==2 and "AA02" not in target[-1].data["message"]
    with patch.object(care.dt_util,"now",return_value=now+timedelta(days=1)):
        hass.bus.async_fire("mobile_app_notification_action", {"action":target[-1].data["data"]["actions"][0]["action"]})
        await hass.async_block_till_done()
    assert mgr.care.panel()["pause"] == (now.date()+timedelta(days=2)).isoformat()
    mgr.care.dispatch(now+timedelta(days=2))
    await hass.async_block_till_done()
    assert len(target)==3 and "AA02" in target[-1].data["message"]
    mgr.care.change(7)
    mgr.care.change(7)
    assert mgr.care.panel()["pause"] == (now.date()+timedelta(days=14)).isoformat()
    mgr.care.change(0)
    assert not mgr.care.panel()["pause"]


def test_summary_counts_unique_cells():
    items = [{"kind": "test", "cell": str(i)} for i in range(8)]
    items.append({"kind":"weak","cell":"0"})
    text = care.summary(items)
    assert "9 Hinweise" in text and "8 verschiedene Akkus" in text and "Erinnerungen" in text


async def test_real_timer_reschedules_once(hass, setup):
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    mgr = setup.runtime_data
    target = async_mock_service(hass, "notify", "mobile_app_test")
    mgr.save_cell("AA01", {})
    mgr.data["cells"]["AA01"]["created"] = 1
    now = care.dt_util.now().replace(second=0, microsecond=0)
    old = now + timedelta(minutes=2)
    due = now + timedelta(minutes=3)
    mgr.save_config(None, {"care_time":old.strftime("%H:%M"), "reminder_targets":["mobile_app_test"]})
    mgr.save_config(None, {"care_time":due.strftime("%H:%M")})
    for when, number in ((old,0), (due,1), (due,1)):
        with patch.object(care.dt_util, "now", return_value=when):
            async_fire_time_changed(hass,care.dt_util.as_utc(when))
            await hass.async_block_till_done()
        assert len(target) == number


async def test_individual_week_does_not_hide_new_items(hass, setup):
    mgr = setup.runtime_data
    target = async_mock_service(hass, "notify", "mobile_app_test")
    mgr.save_config(None, {"reminder_targets":["mobile_app_test"]})
    now = care.dt_util.now()
    mgr.create_series("AA",2,1,1900)
    mgr.data["cells"]["AA01"]["created"] = 1
    mgr.care.change(7,"test:AA01")
    mgr.care.dispatch(now)
    await hass.async_block_till_done()
    assert not target
    mgr.data["cells"]["AA02"]["created"] = 1
    for day in (1, 2, 6, 7):
        mgr.care.dispatch(now+timedelta(days=day))
    await hass.async_block_till_done()
    assert len(target) == 2
    assert "AA02" in target[0].data["message"] and "AA01" in target[1].data["message"]


@pytest.mark.parametrize("targets", [[], ["missing"]])
async def test_retry_without_service(hass, setup, targets):
    mgr = setup.runtime_data
    mgr.save_cell("AA01", {})
    mgr.data["cells"]["AA01"]["created"] = 1
    mgr.save_config(None, {"reminder_targets": targets})
    now = care.dt_util.now()
    mgr.care.dispatch(now)
    assert not mgr.data["reminder_sent"] and "token" not in mgr.care.state
    target = async_mock_service(hass, "notify", "mobile_app_test")
    mgr.save_config(None, {"reminder_targets": ["mobile_app_test"]})
    for day in (1, 2):
        mgr.care.dispatch(now + timedelta(days=day))
    await hass.async_block_till_done()
    assert len(target) == 1


@pytest.mark.parametrize("group,label", [("notify_targets", "Akku fertig und Fehler"),
                                         ("reminder_targets", "Akkupflege")])
async def test_push_preview(hass, setup, hass_ws_client, group, label):
    from copy import deepcopy

    mgr = setup.runtime_data
    mgr.care.change(7)
    before = deepcopy(mgr.data)
    calls = async_mock_service(hass, "notify", "mobile_app_test")

    async def broken(call):
        raise ValueError("unavailable")

    async def slow(call):
        raise TimeoutError

    hass.services.async_register("notify", "broken", broken)
    hass.services.async_register("notify", "slow", slow)
    ws = await hass_ws_client(hass)
    await ws.send_json(dict(id=1, type=f"{DOMAIN}/push_test", group=group, targets=[
        "mobile_app_test", "broken", "missing", "mobile_app_test", "slow", "send_message"]))
    reply = await ws.receive_json()
    assert reply["success"], reply
    assert reply["result"] == {"mobile_app_test": "accepted", "broken": "failed",
                               "missing": "missing", "slow": "timeout", "send_message": "missing"}
    assert len(calls) == 1
    assert label in calls[0].data["message"]
    assert calls[0].data["data"] == {"url": "/mc3000", "clickAction": "/mc3000"}
    assert before == mgr.data
    await ws.send_json(dict(id=2, type=f"{DOMAIN}/push_test", group=group, targets=[]))
    assert not (await ws.receive_json())["success"]


async def test_deleted_reminders_remove_summary(hass, setup):
    """Once every reminder of a summary is deleted, phones and bell lose it too (19.12.2026)."""
    from homeassistant.components import persistent_notification as pn
    from homeassistant.setup import async_setup_component
    await async_setup_component(hass, "notify", {})
    mgr = setup.runtime_data
    phone = async_mock_service(hass, "notify", "mobile_app_test")
    mgr.save_config(None, {"reminder_targets": ["mobile_app_test", "persistent_notification"]})
    mgr.create_series("AA", 2, 1, 1900)
    for c in mgr.data["cells"].values():
        c["created"] = 1
    mgr.care.dispatch(care.dt_util.now())
    await hass.async_block_till_done()
    tag = phone[0].data["data"]["tag"]
    assert tag.startswith(f"{DOMAIN}_care_") and tag in pn._async_get_or_create_notifications(hass)
    keys = [x["key"] for x in mgr.reminders()]
    mgr.care.done(keys[0])
    await hass.async_block_till_done()
    assert len(phone) == 1 and tag in pn._async_get_or_create_notifications(hass)  # one still open
    mgr.care.done(keys[1])
    await hass.async_block_till_done()
    assert phone[-1].data == {"message": "clear_notification", "data": {"tag": tag}}
    assert tag not in pn._async_get_or_create_notifications(hass)
    assert mgr.care.state["pushes"] == []



async def test_damaged_push_list_does_not_block_delete(hass, setup):
    mgr = setup.runtime_data
    mgr.create_series("AA", 1, 1, 1900)
    mgr.data["cells"]["AA01"]["created"] = 1
    mgr.care.state["pushes"] = [None, {"tag": "x"}, {"tag": "y", "keys": 5}, {"tag": "z", "keys": [[1], None]}]
    mgr.care.done(mgr.reminders()[0]["key"])
    assert mgr.care.state["pushes"] == []
    mgr.care.state["pushes"] = "kaputt"
    mgr.care._clear_done_pushes()
    assert mgr.care.state["pushes"] == []



async def test_summary_goes_when_notices_resolve_themselves(hass, setup):
    """A notice that went away on its own also removes the summary (19.12.2026)."""
    from pytest_homeassistant_custom_component.common import async_fire_time_changed
    mgr = setup.runtime_data
    phone = async_mock_service(hass, "notify", "mobile_app_test")
    mgr.save_config(None, {"reminder_targets": ["mobile_app_test"]})
    mgr.create_series("AA", 1, 1, 1900)
    mgr.data["cells"]["AA01"]["created"] = 1
    mgr.care.dispatch(care.dt_util.now())
    await hass.async_block_till_done()
    tag = phone[0].data["data"]["tag"]
    mgr.delete_cells(["AA01"])
    async_fire_time_changed(hass, care.dt_util.utcnow() + timedelta(seconds=31))
    await hass.async_block_till_done()
    assert phone[-1].data == {"message": "clear_notification", "data": {"tag": tag}}
    assert mgr.care.state["pushes"] == []
