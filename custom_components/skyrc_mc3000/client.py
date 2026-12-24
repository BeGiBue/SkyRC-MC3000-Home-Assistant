"""BLE transport for the MC3000. One request at a time, guarded by a lock."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Any

from bleak.backends.device import BLEDevice
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from . import protocol as p
from .const import CHAR_UUID

_LOGGER = logging.getLogger(__name__)

REQUEST_TIMEOUT = 3.0
START_ACK_S = 1.0  # the checks after a start begin only then


class ChargerNotConnected(Exception):
    """Raised when a command is sent while disconnected."""


class MC3000Client:
    def __init__(
        self,
        device_getter: Callable[[], BLEDevice | None],
        name: str,
        on_disconnect: Callable[[], None] | None = None,
    ) -> None:
        self._device_getter = device_getter
        self._name = name
        self._on_disconnect = on_disconnect
        self._client: Any = None
        self._queue: asyncio.Queue[bytes] = asyncio.Queue()
        self._lock = asyncio.Lock()
        self._curve_buf = bytearray()

    @property
    def connected(self) -> bool:
        return bool(self._client and self._client.is_connected)

    async def connect(self) -> None:
        if self.connected:
            return
        device = self._device_getter()
        if device is None:
            raise ChargerNotConnected("Lader nicht in Bluetooth-Reichweite")
        self._client = await establish_connection(
            BleakClientWithServiceCache,
            device,
            self._name,
            disconnected_callback=self._handle_disconnect,
            max_attempts=3,
        )
        await self._client.start_notify(CHAR_UUID, self._handle_notify)
        _LOGGER.debug("Connected to %s", device.address)

    async def disconnect(self) -> None:
        client, self._client = self._client, None
        if client is not None and client.is_connected:
            try:
                await client.disconnect()
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Error while disconnecting", exc_info=True)

    def _handle_disconnect(self, _client: Any) -> None:
        _LOGGER.debug("Charger disconnected")
        if self._on_disconnect:
            self._on_disconnect()

    def _handle_notify(self, _sender: Any, data: bytearray) -> None:
        self._queue.put_nowait(bytes(data))

    async def _write(self, data: bytes) -> None:
        if not self.connected:
            raise ChargerNotConnected("Lader nicht verbunden")
        await self._client.write_gatt_char(CHAR_UUID, data, response=False)

    def _drain(self) -> None:
        while not self._queue.empty():
            self._queue.get_nowait()
        self._curve_buf.clear()

    async def _wait(self, match: Callable[[bytes], bool], timeout: float) -> bytes:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while True:
            left = deadline - loop.time()
            if left <= 0:
                raise TimeoutError("Keine Antwort vom Lader")
            data = await asyncio.wait_for(self._queue.get(), left)
            if match(data):
                return data

    async def _request(self, frame: bytes, match: Callable[[bytes], bool]) -> bytes:
        async with self._lock:
            self._drain()
            await self._write(frame)
            return await self._wait(match, REQUEST_TIMEOUT)

    # ---------------------------------------------------------------- reads

    async def get_status(self, slot: int) -> p.SlotStatus:
        data = await self._request(
            p.cmd_status(slot),
            lambda d: len(d) >= p.FRAME_LEN and d[1] == p.Op.STATUS and d[2] == slot,
        )
        return p.parse_status(data)

    async def get_basic(self) -> p.BasicSettings:
        data = await self._request(
            p.cmd_get_basic(),
            lambda d: len(d) >= p.FRAME_LEN and d[1] == p.Op.GET_BASIC,
        )
        return p.parse_basic(data)

    async def get_version(self) -> dict[str, str]:
        data = await self._request(
            p.cmd_version(),
            lambda d: len(d) >= p.FRAME_LEN and d[1] == p.Op.VERSION,
        )
        return p.parse_version(data)

    async def get_curve(self, slot: int) -> dict[str, Any]:
        async with self._lock:
            self._drain()
            await self._write(p.cmd_curve(slot))
            buf = bytearray()
            loop = asyncio.get_running_loop()
            deadline = loop.time() + 6.0
            while len(buf) < p.CURVE_LEN:
                left = deadline - loop.time()
                if left <= 0:
                    raise TimeoutError("Spannungskurve unvollständig")
                chunk = await asyncio.wait_for(self._queue.get(), left)
                if not buf and not (len(chunk) >= 2 and chunk[1] == p.Op.CURVE):
                    continue
                buf.extend(chunk)
            return p.parse_curve(bytes(buf))

    # --------------------------------------------------------------- writes

    async def reset_device(self, kind: str) -> None:
        op = {"factory": p.Op.RESTORE_FACTORY, "calibration": p.Op.RESTORE_CALIBRATION}[kind]
        await self._request(p.frame(op), lambda data: len(data) == p.FRAME_LEN
                            and data[:2] == bytes((p.HEADER, op)) and data[3] == 0xF0)

    async def set_basic(self, settings: p.BasicSettings) -> None:
        async with self._lock:
            self._drain()
            await self._write(p.cmd_set_basic(settings))
            try:
                reply = await self._wait(lambda d: p.is_ack(d, p.Op.SET_BASIC) is not None, 2.0)
                if reply[2] == 0:
                    raise ValueError("MC3000 rejected the settings")
            except TimeoutError:
                _LOGGER.debug("No ack for set_basic")

    async def stop(self, mask: int) -> None:
        async with self._lock:
            await self._write(p.cmd_stop(mask))

    async def start(self, mask: int) -> bool:
        """Start the slots; True if the charger acknowledged the command.

        Only for the diagnostics: without an ack the slot may run as well.
        """
        async with self._lock:
            self._drain()
            await self._write(p.cmd_start(mask))
            try:
                await self._wait(lambda d: p.is_ack(d, p.Op.START, mask) is not None, START_ACK_S)
            except Exception:  # noqa: BLE001 - the command is out, the caller checks the slots
                return False
            return True

    async def write_profile(self, slot: int, params: p.ProfileParams) -> bool | None:
        """Stop the slot, then write the 40-byte profile as two chunks.

        Returns the ack result if the charger sent one. An ack does not prove
        the profile is active; the caller verifies via a status read.
        """
        mask = 1 << slot
        first, second = p.split_profile(p.build_profile(mask, params))
        async with self._lock:
            self._drain()
            await self._write(p.cmd_stop(mask))
            await asyncio.sleep(0.5)
            self._drain()
            await self._write(first)
            await asyncio.sleep(0.05)
            await self._write(second)
            try:
                data = await self._wait(
                    lambda d: p.is_ack(d, p.Op.SET_PROFILE, mask) is not None, 2.0
                )
                return p.is_ack(data, p.Op.SET_PROFILE, mask)
            except TimeoutError:
                return None
