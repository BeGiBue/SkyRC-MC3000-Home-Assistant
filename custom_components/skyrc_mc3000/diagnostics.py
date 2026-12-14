"""Home Assistant diagnostics. Export only the fields listed here."""
from datetime import UTC, datetime
from typing import Any

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant

from . import MC3000ConfigEntry
from .const import CONF_ADDRESS, NAME


def _timestamp(value: float | None) -> str | None:
    return datetime.fromtimestamp(value, UTC).isoformat() if value is not None else None


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: MC3000ConfigEntry
) -> dict[str, Any]:
    """Read the cached advertisement, not necessarily the active GATT route."""
    manager = entry.runtime_data
    signal = None
    receiver = None
    try:
        info = bluetooth.async_last_service_info(hass, entry.data[CONF_ADDRESS])
        if info is not None:
            signal = info.rssi
            scanner = bluetooth.async_scanner_by_source(hass, info.source)
            if scanner is not None:
                receiver = "proxy" if isinstance(scanner, bluetooth.BaseHaRemoteScanner) else "local"
    except (KeyError, RuntimeError):
        # The Bluetooth integration may already be unloading.
        pass
    return {
        "model": NAME,
        "firmware": manager.version.get("firmware"),
        "hardware": manager.version.get("hardware"),
        "connected": manager.connected,
        "last_advertisement": {"receiver": receiver, "rssi_dbm": signal},
        "since_setup": {
            "last_connected": _timestamp(manager.last_connected_at),
            "last_reading": _timestamp(manager.last_reading_at),
            "disconnect_count": manager.disconnect_count,
            "last_disconnect": _timestamp(manager.last_disconnect_at),
            "recent_errors": [
                {"time": _timestamp(ts), "reason": reason, "slot": slot}
                for ts, reason, slot in manager.diagnostic_events
            ],
        },
    }
