"""WebSocket API used by the dashboard card and the admin panel."""

from __future__ import annotations

import asyncio
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from . import care, health
from .const import DOMAIN
from .shared import hub_of

ENTRY = vol.Optional("entry_id")


def _mgr(hass: HomeAssistant, msg: dict[str, Any]):
    from . import get_manager

    return get_manager(hass, msg.get("entry_id"))


def _err(connection, msg, err: Exception) -> None:
    connection.send_error(msg["id"], "failed", str(err))


@callback
def async_register_websocket(hass: HomeAssistant) -> None:
    for handler in (
        ws_subscribe,
        ws_chargers,
        ws_plan,
        ws_start,
        ws_stop,
        ws_curve,
        ws_logs,
        ws_curves_export,
        ws_banner_dismiss,
        ws_beep,
        ws_device_reset,
        ws_device_settings,
        ws_plug,
        ws_emergency,
        ws_cells,
        ws_cell_resistance,
        ws_cell_save,
        ws_cell_decline_capacity,
        ws_cell_series,
        ws_cell_delete,
        ws_cell_preview,
        ws_config_get,
        ws_config_save,
        ws_reminders,
        ws_care_change,
        ws_care_done,
        ws_notify_services,
        ws_push_test,
        ws_types_save,
        ws_override_backup_clear,
        ws_unlabeled_reset,
    ):
        websocket_api.async_register_command(hass, handler)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/subscribe", ENTRY: str, vol.Optional("changes_only"): bool, vol.Optional("panel"): bool})
@callback
def ws_subscribe(hass, connection, msg):
    try:
        mgr = _mgr(hass, msg)
    except HomeAssistantError as err:
        _err(connection, msg, err)
        return

    previous = {}

    @callback
    def push() -> None:
        if mgr.closed:  # entry unloaded or reloaded: the card subscribes again
            connection.send_message(websocket_api.event_message(msg["id"], {"closed": True}))
            return
        state = mgr.state()
        if msg.get("panel") and connection.user.is_admin and not previous:
            state["reminder_count"] = len(mgr.reminders())
        if msg.get("changes_only"):
            # First message of every subscription is complete, including reconnects.
            for field in ("models", "cells"):
                if previous.get(field) == state[field]:
                    del state[field]
                else:
                    previous[field] = state[field]
        connection.send_message(websocket_api.event_message(msg["id"], state))

    connection.subscriptions[msg["id"]] = mgr.add_listener(push)
    connection.send_result(msg["id"])
    push()


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/chargers"})
@websocket_api.require_admin
@callback
def ws_chargers(hass, connection, msg):
    """For the panel: also there if the first charger is not ready."""
    connection.send_result(msg["id"], {"chargers": hub_of(hass).overview()})


REQS = vol.Required("requests")
REQ_SCHEMA = vol.All([
    {
        vol.Required("slot"): vol.All(int, vol.Range(min=0, max=3)),
        vol.Optional("cell"): vol.Any(None, str),
        vol.Optional("model"): vol.Any(None, str),
    }
], vol.Length(max=4))


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/plan", ENTRY: str, REQS: REQ_SCHEMA, vol.Required("action"): str}
)
@callback
def ws_plan(hass, connection, msg):
    mgr = _mgr(hass, msg)
    connection.send_result(msg["id"], {"plans": [p.to_dict() for p in mgr.plan(msg["requests"], msg["action"])]})


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/start", ENTRY: str, REQS: REQ_SCHEMA, vol.Required("action"): str}
)
@websocket_api.async_response
async def ws_start(hass, connection, msg):
    try:
        res = await _mgr(hass, msg).start(msg["requests"], msg["action"])
    except Exception as err:  # noqa: BLE001
        _err(connection, msg, err)
        return
    connection.send_result(msg["id"], {"results": res})


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/stop", ENTRY: str, vol.Required("slot"): vol.All(int, vol.Range(min=0, max=3))}
)
@websocket_api.async_response
async def ws_stop(hass, connection, msg):
    try:
        await _mgr(hass, msg).stop(msg["slot"])
    except Exception as err:  # noqa: BLE001
        _err(connection, msg, err)
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/curve", ENTRY: str, vol.Required("slot"): vol.All(int, vol.Range(min=0, max=3))}
)
@websocket_api.async_response
async def ws_curve(hass, connection, msg):
    try:
        res = await _mgr(hass, msg).curve(msg["slot"])
    except Exception as err:  # noqa: BLE001
        _err(connection, msg, err)
        return
    connection.send_result(msg["id"], res)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/curves_export", ENTRY: str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_curves_export(hass, connection, msg):
    mgr = _mgr(hass, msg)
    try:
        curves = await mgr.export_curves()
    except Exception as err:
        _err(connection, msg, err)
        return
    connection.send_result(msg["id"], {
        "version": mgr.version,
        "types": mgr.data["types"],
        "cells": {code: {"model": c["model"], "nominal_mah": c.get("nominal_mah"),
                         "capacity_mah": c.get("capacity_mah"), "tests": c.get("tests", []),
                         "ir": c.get("ir", []), "ir_ts": c.get("ir_ts", []),
                         "cv_tail_min": c.get("cv_tail_min", [])}
                  for code, c in mgr.data["cells"].items()},
        "curves": curves,
    })


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/logs", ENTRY: str, vol.Optional("slot"): vol.All(int, vol.Range(min=0, max=3))})
@callback
def ws_logs(hass, connection, msg):
    logs = _mgr(hass, msg).logs(msg.get("slot"))
    connection.send_result(msg["id"], {"slots": {str(k): v for k, v in logs.items()}})


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/banner_dismiss", ENTRY: str, vol.Required("banner_id"): int}
)
@callback
def ws_banner_dismiss(hass, connection, msg):
    _mgr(hass, msg).dismiss_banner(msg["banner_id"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/beep", ENTRY: str, vol.Required("on"): bool}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_beep(hass, connection, msg):
    try:
        await _mgr(hass, msg).set_beep(msg["on"])
    except Exception as err:  # noqa: BLE001
        _err(connection, msg, err)
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/plug", ENTRY: str, vol.Required("on"): bool}
)
@websocket_api.async_response
async def ws_plug(hass, connection, msg):
    try:
        await _mgr(hass, msg).plug.turn(msg["on"])
    except Exception as err:  # noqa: BLE001
        _err(connection, msg, err)
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/emergency", ENTRY: str,
    vol.Required("action"): vol.In(["cut", "unlock"]),
    vol.Required("switch"): str, vol.Required("revision"): str,
    vol.Required("confirmed"): vol.All(bool, vol.In([True])),
})
@websocket_api.async_response
async def ws_emergency(hass, connection, msg):
    try:
        plug = _mgr(hass, msg).plug
        # A disconnected dashboard must not cancel an accepted request.
        await asyncio.shield(hass.async_create_task(
            plug.emergency(msg["action"], msg["switch"], msg["revision"])
        ))
    except Exception as err:
        _err(connection, msg, err)
        return
    connection.send_result(msg["id"], plug.view())


# ------------------------------------------------------------------ admin


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/cell_resistance", ENTRY: str, vol.Optional("details"): bool,
    vol.Required("code"): str,
})
@websocket_api.require_admin
@callback
def ws_cell_resistance(hass, connection, msg):
    cell = _mgr(hass, msg).data["cells"].get(msg["code"])
    if cell is None:
        connection.send_error(msg["id"], "not_found", "Akku nicht gefunden")
        return
    result = {"values": cell.get("ir", []), "dates": cell.get("ir_ts", [])}
    if msg.get("details"):
        mgr = _mgr(hass, msg)
        result["cell"] = mgr.cell_view(msg["code"], cell)
        peers = [c for c in mgr.data["cells"].values() if c is not cell and c["model"] == cell["model"]]
        result["cell"]["advice"] = health.advice(cell, peers, mgr.data["rules"])
        result["cell"].update(tests=cell.get("tests", []), history=cell.get("history", [])[-1:])
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/cells", ENTRY: str, vol.Optional("compact"): bool})
@websocket_api.require_admin
@callback
def ws_cells(hass, connection, msg):
    mgr = _mgr(hass, msg)
    cells = [mgr.cell_view(code, c, overview=bool(msg.get("compact")))
             for code, c in sorted(mgr.data["cells"].items())]
    for c in cells:
        if msg.get("compact"):
            c.pop("overrides", None)
            continue
        c["history"] = mgr.data["cells"][c["code"]].get("history", [])[-1:]
        c["tests"] = mgr.data["cells"][c["code"]].get("tests", [])
        c["ir_series"] = mgr.data["cells"][c["code"]].get("ir", [])[-30:]
    connection.send_result(msg["id"], {"cells": cells, "active": mgr.busy_cells(),
                                        "active_at": {code: mgr.hub.name_of(key) for code, (key, _) in mgr.hub.busy().items()}
                                        if mgr.is_one_of_many else {}})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/cell_decline_capacity",
        ENTRY: str,
        vol.Required("code"): str,
        vol.Required("ts"): vol.Any(int, float),
        vol.Required("mah"): int,
    }
)
@websocket_api.require_admin
@callback
def ws_cell_decline_capacity(hass, connection, msg):
    try:
        _mgr(hass, msg).decline_capacity(msg["code"], msg["ts"], msg["mah"])
    except ValueError as err:
        _err(connection, msg, err)
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/cell_save",
        ENTRY: str,
        vol.Required("code"): str,
        vol.Optional("nominal_mah"): vol.Any(None, int),
        vol.Optional("capacity_mah"): vol.Any(None, int),
        vol.Optional("note"): str,
        vol.Optional("overrides"): dict,
    }
)
@websocket_api.require_admin
@callback
def ws_cell_save(hass, connection, msg):
    payload = {k: msg[k] for k in ("nominal_mah", "capacity_mah", "note", "overrides") if k in msg}
    try:
        res = _mgr(hass, msg).save_cell(msg["code"], payload)
    except ValueError as err:
        _err(connection, msg, err)
        return
    connection.send_result(msg["id"], res)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/cell_series",
        ENTRY: str,
        vol.Required("model"): str,
        vol.Required("count"): int,
        vol.Optional("start", default=1): int,
        vol.Optional("nominal_mah"): vol.Any(None, int),
        vol.Optional("note", default=""): str,
    }
)
@websocket_api.require_admin
@callback
def ws_cell_series(hass, connection, msg):
    try:
        codes = _mgr(hass, msg).create_series(
            msg["model"], msg["count"], msg["start"], msg.get("nominal_mah"), msg["note"]
        )
    except ValueError as err:
        _err(connection, msg, err)
        return
    connection.send_result(msg["id"], {"codes": codes})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/cell_delete",
        ENTRY: str,
        vol.Exclusive("code", "which"): str,
        vol.Exclusive("codes", "which"): [str],
    }
)
@websocket_api.require_admin
@callback
def ws_cell_delete(hass, connection, msg):
    codes = msg.get("codes") or ([msg["code"]] if msg.get("code") else [])
    try:
        deleted = _mgr(hass, msg).delete_cells(codes)
    except ValueError as err:
        _err(connection, msg, err)
        return
    connection.send_result(msg["id"], {"deleted": deleted})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/cell_preview",
        ENTRY: str,
        vol.Required("model"): str,
        vol.Required("capacity_mah"): int,
        vol.Optional("nominal_mah"): int,
        vol.Optional("overrides", default={}): dict,
    }
)
@websocket_api.require_admin
@callback
def ws_cell_preview(hass, connection, msg):
    try:
        res = _mgr(hass, msg).preview(msg["model"], msg["capacity_mah"], msg["overrides"], msg.get("nominal_mah"))
    except (ValueError, KeyError) as err:
        _err(connection, msg, err)
        return
    connection.send_result(msg["id"], res)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/config_get", ENTRY: str, vol.Optional("view"): vol.In(["cells", "types", "rules", "settings"])})
@websocket_api.require_admin
@callback
def ws_config_get(hass, connection, msg):
    mgr = _mgr(hass, msg)
    from .rules import CHEM_BY_NAME, CHEM_LABEL, chemistries_view

    view = msg.get("view")
    result = {"settings": mgr.data["settings"] if view in (None, "settings")
              else {"chemistries": mgr.data["settings"].get("chemistries")}}
    damaged = mgr.damaged_view()
    if any(damaged.values()):
        result["damaged"] = damaged
    if view == "settings":
        result["device_texts"] = mgr.device.texts
    if view in (None, "rules"):
        result["rules"] = mgr.data["rules"]
    if view in (None, "types", "cells"):
        result["types"] = mgr.types_view()
    if view in (None, "types"):
        result.update(chem_labels=CHEM_LABEL,
                      chem_groups={k: v[0] for k, v in CHEM_BY_NAME.items()},
                      override_backup=mgr.override_backup_view())
    if view in (None, "settings", "rules"):
        result["chemistries"] = chemistries_view()
    if view in (None, "rules"):
        from .rules import CHEMISTRIES, program_order

        result["program_order"] = {}
        for key in CHEMISTRIES:
            order, hidden = program_order(key, mgr.data["settings"])
            result["program_order"][key] = {"order": order, "hidden": sorted(hidden)}
    if view in (None, "settings"):
        result["settings"] = dict(result["settings"], care_defaults=care.DEFAULTS, care_labels=CHEM_LABEL)
        result["unlabeled_stats"] = mgr.unlabeled_view()
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/types_save", ENTRY: str, vol.Required("types"): [dict]}
)
@websocket_api.require_admin
@callback
def ws_types_save(hass, connection, msg):
    try:
        _mgr(hass, msg).save_types(msg["types"])
    except (ValueError, TypeError, KeyError) as err:
        _err(connection, msg, err)
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/unlabeled_reset", ENTRY: str, vol.Required("confirmed"): True}
)
@websocket_api.require_admin
@callback
def ws_unlabeled_reset(hass, connection, msg):
    _mgr(hass, msg).unlabeled_reset()
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/override_backup_clear", ENTRY: str, vol.Required("confirmed"): True}
)
@websocket_api.require_admin
@callback
def ws_override_backup_clear(hass, connection, msg):
    _mgr(hass, msg).override_backup_clear()
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/config_save",
        ENTRY: str,
        vol.Optional("rules"): dict,
        vol.Optional("settings"): dict,
    }
)
@websocket_api.require_admin
@callback
def ws_config_save(hass, connection, msg):
    try:
        _mgr(hass, msg).save_config(msg.get("rules"), msg.get("settings"))
    except (ValueError, TypeError) as err:
        _err(connection, msg, err)
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/reminders", ENTRY: str})
@websocket_api.require_admin
@callback
def ws_reminders(hass, connection, msg):
    connection.send_result(msg["id"], _mgr(hass, msg).care.panel())


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/care_change", ENTRY: str,
    vol.Required("days"): vol.In([0, 1, 7]), vol.Optional("key"): str,
    vol.Required("revision"): str,
})
@websocket_api.require_admin
@callback
def ws_care_change(hass, connection, msg):
    try:
        scheduler = _mgr(hass, msg).care
        if msg["revision"] != scheduler.state.get("revision", ""):
            raise ValueError("Erinnerungen wurden geändert. Bitte den Tab erneut öffnen.")
        scheduler.change(msg["days"], msg.get("key"))
        connection.send_result(msg["id"], scheduler.panel())
    except (ValueError, HomeAssistantError) as err:
        _err(connection, msg, err)


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/care_done", ENTRY: str,
    vol.Required("key"): str, vol.Required("revision"): str,
})
@websocket_api.require_admin
@callback
def ws_care_done(hass, connection, msg):
    try:
        scheduler = _mgr(hass, msg).care
        if msg["revision"] != scheduler.state.get("revision", ""):
            raise ValueError("Erinnerungen wurden geändert. Bitte den Tab erneut öffnen.")
        scheduler.done(msg["key"])
        connection.send_result(msg["id"], scheduler.panel())
    except (ValueError, HomeAssistantError) as err:
        _err(connection, msg, err)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/notify_services"})
@websocket_api.require_admin
@callback
def ws_notify_services(hass, connection, msg):
    svcs = sorted(hass.services.async_services().get("notify", {}).keys())
    connection.send_result(msg["id"], {"services": svcs})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/push_test", ENTRY: str,
    vol.Required("group"): vol.In(["notify_targets", "reminder_targets"]),
    vol.Required("targets"): vol.All([str], vol.Length(min=1)),
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_push_test(hass, connection, msg):
    """Test the selected services without changing settings or reminder state."""
    url = _mgr(hass, msg).data["settings"].get("notify_url") or "/mc3000"
    tr = _mgr(hass, msg).t
    label = tr("Akkupflege" if msg["group"] == "reminder_targets" else "Akku fertig und Fehler")

    async def send(service):
        if service in ("notify", "send_message") or not hass.services.has_service("notify", service):
            return "missing"
        payload = {"title": tr("MC3000 · Testnachricht"), "message": tr("Test für {label}.", label=label)}
        if service.startswith("mobile_app_"):
            payload["data"] = {"url": url, "clickAction": url}
        try:
            async with asyncio.timeout(15):
                await hass.services.async_call("notify", service, payload, blocking=True)
        except TimeoutError:
            return "timeout"
        except Exception:  # A failed integration must not hide other recipients' results.
            return "failed"
        return "accepted"

    targets = list(dict.fromkeys(msg["targets"]))
    results = await asyncio.gather(*(send(service) for service in targets))
    connection.send_result(msg["id"], dict(zip(targets, results, strict=True)))


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/device_reset", ENTRY: str,
    vol.Required("kind"): vol.In(["factory", "calibration"]),
    vol.Required("language"): str,
    vol.Required("step"): vol.In(["begin", "confirm", "cancel"]),
    vol.Optional("token"): str, vol.Optional("word"): str,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_device_reset(hass, connection, msg):
    try:
        result = await _mgr(hass, msg).device.reset(connection, msg)
    except Exception:
        result = "unknown"
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/device_settings", ENTRY: str,
    vol.Optional("original"): dict, vol.Optional("values"): dict,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_device_settings(hass, connection, msg):
    try:
        result = await _mgr(hass, msg).device.settings(msg)
    except Exception:
        result = {"status": "uncertain" if "values" in msg else "unavailable"}
    connection.send_result(msg["id"], result)
