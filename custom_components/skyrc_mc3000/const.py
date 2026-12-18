"""Constants for the SkyRC MC3000 integration."""

from __future__ import annotations

DOMAIN = "skyrc_mc3000"
NAME = "SkyRC MC3000"

CONF_ADDRESS = "address"
CONF_ENTITY_PREFIX = "entity_prefix"

# BLE
SERVICE_UUID = "0000ffe0-0000-1000-8000-00805f9b34fb"
CHAR_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
DEVICE_NAMES = ("SimpleBLEPeripheral", "Charger", "HitecCharger")
# SkyRC part number of the MC3000 (SK-100083), sent in the manufacturer data
# after the reversed device address
PRODUCT_CODE = b"100083"

SLOTS = (0, 1, 2, 3)  # zero-based internally, shown as 1..4

POLL_INTERVAL_S = 5.0
RECONNECT_DELAY_S = 10.0

# Frontend
STATIC_URL = "/skyrc_mc3000_static"
PANEL_URL_PATH = "mc3000"
PANEL_COMPONENT = "mc3000-panel"
CARD_FILE = "mc3000-card.js"
PANEL_FILE = "mc3000-panel.js"

# Events fired on the HA bus
EVENT_SLOT_FINISHED = f"{DOMAIN}_slot_finished"
EVENT_SLOT_ERROR = f"{DOMAIN}_slot_error"
EVENT_REMINDER = f"{DOMAIN}_reminder"

STORAGE_VERSION = 1
