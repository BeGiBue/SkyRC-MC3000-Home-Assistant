"""Simulate device operations. Never connect to a physical charger."""
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.skyrc_mc3000 import protocol as p
from custom_components.skyrc_mc3000.client import MC3000Client
from custom_components.skyrc_mc3000.const import DOMAIN
from .test_integration import setup, _custom  # noqa: F401


@pytest.mark.parametrize("kind,language,word,opcode", [
    ("factory", "de-DE", "zurücksetzen", 0x65),
    ("calibration", "en", "calibration", 0x66),
    ("factory", "fr", "reset", 0x65),  # no French texts: English, as in the panel
])
async def test_device_reset(hass, setup, hass_ws_client, kind, language, word, opcode):
    mgr = setup.runtime_data
    mgr.client.connected = True
    mgr.client.reset_device = AsyncMock()
    ws = await hass_ws_client(hass)
    counter = 0

    async def request(step, **values):
        nonlocal counter
        counter += 1
        data = dict(id=counter, type=f"{DOMAIN}/device_reset", kind=kind, language=language, step=step)
        await ws.send_json({**data, **values})
        response = await ws.receive_json()
        assert response["success"]
        return response["result"]

    assert await request("confirm", word=word) == "blocked"
    token = await request("begin")
    assert await request("cancel", token=token) == "cancelled"
    assert await request("confirm", token=token, word=word) == "blocked"
    token = await request("begin")
    assert await request("confirm", token=token, word="wrong") == "blocked"
    token = await request("begin")
    other = "de" if not language.startswith("de") else "en"
    assert await request("confirm", token=token, word=word, language=other) == "blocked"
    token = await request("begin")
    mgr.client.slots[3].status = p.STATUS_PAUSE
    assert await request("confirm", token=token, word=word) == "blocked"
    mgr.client.slots[3].status = p.STATUS_STANDBY
    mgr.client.reset_device.assert_not_awaited()
    token = await request("begin")
    assert await request("confirm", token=token, word=word) == "ack"
    assert await request("confirm", token=token, word=word) == "blocked"
    mgr.client.reset_device.assert_awaited_once_with(kind)
    mgr.client.reset_device.side_effect = TimeoutError
    token = await request("begin")
    assert await request("confirm", token=token, word=word) == "unknown"
    assert mgr.client.reset_device.await_count == 2

    with patch.object(MC3000Client, "_request", new_callable=AsyncMock) as send:
        await MC3000Client.reset_device(MC3000Client.__new__(MC3000Client), kind)
        frame, match = send.await_args.args
        assert frame == p.frame(opcode)
        assert not match(p.frame(opcode))
        assert match(bytes([15, opcode, 1, 240])+bytes(16))


async def test_device_reset_serializes_beep_and_refreshes(hass, setup):
    import asyncio
    from homeassistant.exceptions import HomeAssistantError

    mgr = setup.runtime_data
    mgr.client.connected = True
    entered, finish = asyncio.Event(), asyncio.Event()

    async def reset(kind):
        entered.set()
        await finish.wait()
        mgr.client.basic.fan = 4

    mgr.client.reset_device = reset
    args = {"kind": "factory", "language": "en"}
    connection = object()
    token = await mgr.device.reset(connection, dict(args, step="begin"))
    task = hass.async_create_task(mgr.device.reset(connection, dict(
        args, step="confirm", token=token, word="RESET")))
    await asyncio.wait_for(entered.wait(), 2)
    try:
        with pytest.raises(HomeAssistantError):
            await mgr.set_beep(False)
    finally:
        finish.set()
    assert await task == "ack"
    assert mgr.basic.fan == 4 and mgr.client.basic_writes == 0


async def test_device_settings(hass, setup, hass_ws_client):
    mgr = setup.runtime_data
    mgr.client.connected = True
    ws = await hass_ws_client(hass)
    sequence = 0

    async def request(**options):
        nonlocal sequence
        sequence += 1
        await ws.send_json(dict(id=sequence, type=f"{DOMAIN}/device_settings", **options))
        reply = await ws.receive_json()
        assert reply["success"]
        return reply["result"]

    state = await request()
    assert state["status"] == "read"
    base = state["values"]
    values = dict(base, fan=5, display=4, temp_unit=1, screensaver=True, input_mv=11500, beep=False)
    for invalid in [dict(fan=10), dict(display=-1), dict(input_mv=9999),
                    dict(input_mv=13001), dict(temp_unit=True), dict(beep=1), dict(extra=3)]:
        assert (await request(original=base, values=dict(values, **invalid)))["status"] == "blocked"
    mgr.client.slots[2].status = p.STATUS_CHARGE
    assert (await request(original=base, values=values))["status"] == "blocked"
    mgr.client.slots[2].status = p.STATUS_STANDBY
    mgr.client.basic.fan = 4
    assert (await request(original=base, values=values))["status"] == "conflict"
    assert mgr.client.basic_writes == 0
    state = await request(original=dict(base, fan=4), values=values)
    assert state["status"] == "saved" and state["values"] == values
    assert mgr.client.basic_writes == 1
    assert (await request(original=values, values=values))["status"] == "unchanged"
    assert mgr.client.basic_writes == 1
    mgr.client.set_basic = AsyncMock()
    assert (await request(original=values, values=base))["status"] == "mismatch"
    mgr.client.set_basic.side_effect = ValueError()
    assert (await request(original=values, values=base))["status"] == "rejected"
    mgr.client.set_basic.side_effect = TimeoutError()
    assert (await request(original=values, values=base))["status"] == "uncertain"


async def test_rejected_basic_ack():
    client = MC3000Client(lambda: None, "test")
    client._write = AsyncMock()
    client._wait = AsyncMock(return_value=bytes([15, 99, 0, 240])+bytes(16))
    with pytest.raises(ValueError):
        await client.set_basic(p.BasicSettings(0, True, 0, False, 0, 11000))


@pytest.mark.parametrize("offset,value", [(3, 2), (5, 255), (6, 10)])
async def test_unknown_values_never_written(hass, setup, offset, value):
    from homeassistant.exceptions import HomeAssistantError

    mgr = setup.runtime_data
    mgr.client.connected = True
    basic = p.BasicSettings(0, True, 0, False, 0, 11000)
    frame = bytearray(p.cmd_set_basic(basic))
    frame[offset] = value
    unknown = p.parse_basic(bytes(frame))
    assert value in unknown.to_dict().values()
    with pytest.raises(ValueError):
        p.cmd_set_basic(unknown)
    mgr.client.get_basic = AsyncMock(return_value=unknown)
    with pytest.raises(HomeAssistantError):
        await mgr.set_beep(False)
    request = dict(original=basic.to_dict(), values=dict(basic.to_dict(), beep=False))
    assert (await mgr.device.settings(request))["status"] == "unsupported"
    assert mgr.client.basic_writes == 0
    mgr.client.get_basic.side_effect = [basic, unknown]
    result = await mgr.device.settings(request)
    assert result["status"] == "unsupported" and result["values"] == unknown.to_dict()
