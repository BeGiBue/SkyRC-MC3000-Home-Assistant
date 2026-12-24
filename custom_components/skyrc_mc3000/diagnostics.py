"""Home Assistant diagnostics. Export only the fields listed here."""
from datetime import UTC, datetime
import time
from typing import Any

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant

from . import MC3000ConfigEntry
from .const import NAME


def _timestamp(value: float | None) -> str | None:
    return datetime.fromtimestamp(value, UTC).isoformat() if value is not None else None


def read_signal(hass: HomeAssistant, address: str) -> dict[str, Any] | None:
    """Signal of the cached advertisement; None while the charger sends none."""
    try:
        info = bluetooth.async_last_service_info(hass, address)
        if info is None:
            return None
        scanner = bluetooth.async_scanner_by_source(hass, info.source)
    except (KeyError, RuntimeError):
        return None  # the Bluetooth integration may already be unloading
    receiver = None
    if scanner is not None:
        receiver = "proxy" if isinstance(scanner, bluetooth.BaseHaRemoteScanner) else "local"
    age = max(0.0, time.monotonic() - getattr(info, "time", time.monotonic()))  # when it was received
    return {"rssi_dbm": info.rssi, "receiver": receiver, "time": time.time() - age}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: MC3000ConfigEntry
) -> dict[str, Any]:
    """Read the cached advertisement, not necessarily the active GATT route."""
    manager = entry.runtime_data
    signal = manager.note_signal()
    return {
        "model": NAME,
        "firmware": manager.version.get("firmware"),
        "hardware": manager.version.get("hardware"),
        "connected": manager.connected,
        "storage": "shared" if manager.uses_shared_storage else "1.x",
        "last_advertisement": {
            "receiver": signal.get("receiver"),
            "rssi_dbm": signal.get("rssi_dbm"),
            "time": _timestamp(signal.get("time")),
        },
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
