from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.skyrc_mc3000.const import DOMAIN


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    yield


@pytest.fixture(autouse=True)
def _no_setup():
    with patch("custom_components.skyrc_mc3000.async_setup_entry", return_value=True), \
         patch("custom_components.skyrc_mc3000.async_setup", return_value=True), \
         patch("homeassistant.components.bluetooth.async_setup", return_value=True):
        yield


async def test_manual_address(hass: HomeAssistant):
    scan = AsyncMock()
    with patch("custom_components.skyrc_mc3000.config_flow.async_discovered_service_info", return_value=[]), \
         patch("homeassistant.components.bluetooth.async_request_active_scan", scan, create=True):
        res = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    scan.assert_awaited_once()
    assert res["type"] is FlowResultType.FORM and res["step_id"] == "manual"
    res = await hass.config_entries.flow.async_configure(res["flow_id"], {"address": "nonsense"})
    assert res["errors"] == {"address": "invalid_address"}
    res = await hass.config_entries.flow.async_configure(res["flow_id"], {"address": "e0-e5-cf-5b-b6-f6"})
    assert res["type"] is FlowResultType.CREATE_ENTRY
    assert res["data"] == {"address": "E0:E5:CF:5B:B6:F6"}


async def test_single_charger(hass):
    flow = hass.config_entries.flow
    with patch("custom_components.skyrc_mc3000.config_flow.async_discovered_service_info", return_value=[]), \
         patch("homeassistant.components.bluetooth.async_request_active_scan", AsyncMock(), create=True):
        first, second = [
            await flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
            for _ in range(2)
        ]
        res = await flow.async_configure(first["flow_id"], {"address": "AA:BB:CC:DD:EE:01"})
        assert res["type"] is FlowResultType.CREATE_ENTRY
        assert second["flow_id"] not in {f["flow_id"] for f in flow.async_progress()}
        for source in (config_entries.SOURCE_USER, config_entries.SOURCE_BLUETOOTH):
            res = await flow.async_init(DOMAIN, context={"source": source})
            assert res["reason"] == "single_instance_allowed"
        assert len(hass.config_entries.async_entries(DOMAIN)) == 1
