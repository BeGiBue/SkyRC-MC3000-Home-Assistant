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
    res = await hass.config_entries.flow.async_configure(res["flow_id"], {"address": "aa-bb-cc-dd-ee-ff"})
    assert res["type"] is FlowResultType.CREATE_ENTRY
    assert res["data"] == {"address": "AA:BB:CC:DD:EE:FF"}


async def test_several_chargers_can_be_added(hass):
    """Each one once, every further one with a name of its own."""
    flow = hass.config_entries.flow
    with patch("custom_components.skyrc_mc3000.config_flow.async_discovered_service_info", return_value=[]), \
         patch("homeassistant.components.bluetooth.async_request_active_scan", AsyncMock(), create=True), \
         patch("custom_components.skyrc_mc3000.async_setup_entry", return_value=True):
        titles = []
        for number in (1, 2, 3):
            res = await flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
            fields = {str(k): k for k in res["data_schema"].schema}
            assert ("name" in fields) is (number > 1)
            data = {"address": f"AA:BB:CC:DD:EE:0{number}"}
            if number == 3:
                data["name"] = "  Keller "
            res = await flow.async_configure(res["flow_id"], data)
            assert res["type"] is FlowResultType.CREATE_ENTRY
            titles.append(res["title"])
        assert titles == ["SkyRC MC3000", "SkyRC MC3000 2", "Keller"]
        res = await flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
        res = await flow.async_configure(res["flow_id"], {"address": "AA:BB:CC:DD:EE:02"})
        assert res["reason"] == "already_configured"
