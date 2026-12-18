"""MC3000 settings and user-confirmed device operations."""
from __future__ import annotations

import json
from pathlib import Path
import secrets
import time
import unicodedata

from . import protocol as p


def languages():
    folder = Path(__file__).with_name("device_languages")
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in folder.glob("*.json")}


def normalized(value):
    return unicodedata.normalize("NFC", value.strip()).lower()


class Device:
    def __init__(self, mgr):
        self.mgr = mgr
        self.texts = {}
        self.pending = None
        self.expiry = None

    def clear(self):
        self.pending = None
        if self.expiry:
            self.expiry.cancel()
            self.expiry = None

    def available(self):
        mgr = self.mgr
        return (not mgr.closed and mgr.connected and not mgr.data["sessions"]
                and not mgr.plug.locked and not mgr.plug.is_off and not mgr.plug.switching_off)

    async def idle(self):
        if not self.available():
            return False
        for slot in range(4):
            status = await self.mgr.client.get_status(slot)
            if status.slot != slot or status.status not in (p.STATUS_STANDBY, p.STATUS_DONE):
                return False
        return self.available()

    async def reset(self, connection, msg):
        kind, lang = msg["kind"], msg["language"]
        action = msg["step"]
        context = (connection, kind, lang)
        if action == "begin":
            if not self.available() or self.mgr._start_lock.locked():
                return "blocked"
            token = secrets.token_hex(16)
            self.clear()
            self.expiry = self.mgr.hass.loop.call_later(120, self.clear)
            self.pending = (context, token, time.monotonic() + 120)
            return token
        pending = self.pending
        if not pending or pending[:2] != (context, msg.get("token")):
            return "blocked"
        self.clear()
        if action == "cancel":
            return "cancelled"
        # same order as the panel: own language, then English, then German
        code = lang.split("-")[0].lower()
        texts = self.texts.get(code) or (code != "de" and self.texts.get("en")) or self.texts["de"]
        word = texts[kind + "_word"]
        if not word or normalized(msg.get("word", "")) != normalized(word):
            return "blocked"
        mgr = self.mgr
        if mgr._start_lock.locked() or time.monotonic() >= pending[2]:
            return "blocked"
        async with mgr._start_lock:
            if not await self.idle() or time.monotonic() >= pending[2]:
                return "blocked"
            mgr.basic = None
            try:
                await mgr.client.reset_device(kind)
            except Exception:
                return "unknown"
            finally:
                if mgr.connected and not mgr.closed:
                    try:
                        mgr.basic = await mgr.client.get_basic()
                    except Exception:
                        mgr.basic = None
                mgr._notify_listeners()
            return "ack"

    async def settings(self, msg):
        mgr = self.mgr
        if not mgr.connected or mgr.closed or mgr._start_lock.locked():
            return {"status": "blocked"}
        async with mgr._start_lock:
            writing = "values" in msg
            if writing and not await self.idle():
                return {"status": "blocked"}
            basic = await mgr.client.get_basic()
            mgr.basic = basic
            mgr._notify_listeners()
            current = basic.to_dict()
            result = {"status": "read", "values": current, "version": mgr.version}
            if not p.valid_basic(current):
                return dict(result, status="unsupported")
            if not writing:
                return result
            values = msg["values"]
            original = msg.get("original", {})
            if not p.valid_basic(values) or not p.valid_basic(original) or not self.available():
                return {"status": "blocked"}
            if current != original:
                return dict(result, status="conflict")
            if current == values:
                return dict(result, status="unchanged")
            try:
                await mgr.client.set_basic(p.BasicSettings(**values))
            except ValueError:
                return dict(result, status="rejected")
            except Exception:
                mgr.basic = None
                mgr._notify_listeners()
                return {"status": "uncertain"}
            try:
                mgr.basic = await mgr.client.get_basic()
            except Exception:
                mgr.basic = None
                return {"status": "uncertain"}
            finally:
                mgr._notify_listeners()
            actual = mgr.basic.to_dict()
            if not p.valid_basic(actual):
                return dict(result, values=actual, status="unsupported")
            return dict(result, values=actual, status="saved" if actual == values else "mismatch")
