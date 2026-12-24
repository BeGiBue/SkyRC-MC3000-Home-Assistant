"""2.0: message ids that belong to one charger (#80)."""
from homeassistant.components import persistent_notification as pn

from .test_integration import _custom, setup  # noqa: F401 (fixtures)


async def test_messages_of_another_charger_stay(hass, setup):
    """Same number, other charger: neither bell nor phone may mix them up."""
    mgr = setup.runtime_data
    sent = []
    hass.services.async_register("notify", "mobile_app_x", lambda call: sent.append(dict(call.data)))
    mgr.data["settings"]["notify_targets"] = ["mobile_app_x"]
    error, done = mgr._banner("error", "Schacht 1 (AA01): Überhitzt."), mgr._banner("done", "Schacht 2 (AA02) ist fertig.")
    foreign = [mgr._error_tag(error).replace(setup.entry_id, "01OTHERCHARGER0000000000AB"),
               mgr._done_tag(done).replace(setup.entry_id, "01OTHERCHARGER0000000000AB"),
               f"skyrc_mc3000_error_{error}", f"skyrc_mc3000_done_{done}", mgr._tag("error"), mgr._tag("done") + "x", str(error), None]
    for tag in foreign:
        hass.bus.async_fire("mobile_app_notification_cleared", {"tag": tag})
        if tag:
            pn.async_create(hass, "x", notification_id=tag)
            pn.async_dismiss(hass, tag)
    await hass.async_block_till_done()
    assert [b["id"] for b in mgr.data["errors"]] == [error] and [b["id"] for b in mgr.banners] == [done]
    assert not sent
    # deleting the own ones leaves a foreign message at the bell and clears only the own push
    pn.async_create(hass, "x", notification_id=foreign[0])
    mgr.dismiss_banner(error)
    hass.bus.async_fire("mobile_app_notification_cleared", {"tag": mgr._done_tag(done)})
    await hass.async_block_till_done()
    assert not mgr.data["errors"] and not mgr.banners
    assert foreign[0] in pn._async_get_or_create_notifications(hass)
    assert {x["data"]["tag"] for x in sent} == {mgr._error_tag(error), mgr._done_tag(done)}


async def test_tag_fits_into_an_ios_push(hass, setup):
    mgr = setup.runtime_data
    assert setup.entry_id in mgr._error_tag(1)
    mgr.entry_id = "0" * 26  # length of a Home Assistant entry id
    assert len(mgr._error_tag(99_999_999).encode()) <= 64
