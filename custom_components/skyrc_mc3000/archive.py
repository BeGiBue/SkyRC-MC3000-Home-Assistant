"""Bounded, per-cell curve storage. Only unfinished writes live in main data."""
from __future__ import annotations

import asyncio
from uuid import uuid4

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

LIMITS = {"tests": 5, "charges": 10}


class CurveArchive:
    def __init__(self, hass, prefix, state, checkpoint=None):
        self.hass = hass
        self.prefix = prefix
        self.state = state
        self.lock = asyncio.Lock()
        self.checkpoint = checkpoint

    def store(self, token):
        if len(token) != 32 or not token.isalnum():
            raise ValueError("Ungültige Kurvenkennung")
        return Store(self.hass, 1, f"{self.prefix}.archive/{token}",
                     private=True, atomic_writes=True)

    async def write(self, token, data):
        await self.store(token).async_save(data)
        # HA may log a write failure without propagating it.
        if await self.store(token).async_load() != data:
            raise HomeAssistantError("Kurven konnten nicht gespeichert werden. Speicherplatz prüfen.")

    async def migrate(self, logs):
        for code, curves in logs.items():
            token = uuid4().hex
            if any(k not in LIMITS or len(rows) > LIMITS[k] for k, rows in curves.items()):
                raise ValueError("Unbekanntes Kurvenformat")
            await self.write(token, curves)
            self.state["index"][code] = token

    def append(self, code, kind, run):
        bucket = self.state["pending"].setdefault(code, {}).setdefault(kind, [])
        bucket.append(dict(run, _id=uuid4().hex))
        del bucket[:-LIMITS[kind]]

    def discard(self, code):
        self.state["pending"].pop(code, None)
        token = self.state["index"].pop(code, None)
        if token:
            self.state["removed"].append(token)

    async def read(self, token):
        data = await self.store(token).async_load()
        if data is None:
            raise HomeAssistantError("Gespeicherte Messkurven fehlen. Bitte die Datensicherung prüfen.")
        return data

    async def flush(self):
        async with self.lock:
            index, pending = self.state["index"], self.state["pending"]
            for code, changes in list(pending.items()):
                old = index.get(code)
                token = old or uuid4().hex
                data = await self.read(old) if old else {}
                if pending.get(code) is not changes:
                    continue
                batch = {k: list(rows) for k, rows in changes.items()}
                for kind, rows in batch.items():
                    # Replaying a checkpoint after a restart must be idempotent.
                    ids = {row["_id"] for row in rows}
                    prior = [row for row in data.get(kind, []) if row.get("_id") not in ids]
                    data[kind] = (prior + rows)[-LIMITS[kind]:]
                await self.write(token, data)
                if pending.get(code) is not changes:
                    if not old:
                        self.state["removed"].append(token)
                    continue
                index[code] = token
                for kind, rows in batch.items():
                    saved = {row["_id"] for row in rows}
                    changes[kind] = [row for row in changes[kind] if row["_id"] not in saved]
                if not any(changes.values()):
                    del pending[code]
            removed = list(self.state["removed"])
            if removed and self.checkpoint:
                # Persist the unlinked index before removing any files.
                await self.checkpoint()
            for token in removed:
                await self.store(token).async_remove()
                self.state["removed"].remove(token)

    async def export(self):
        await self.flush()
        async with self.lock:
            result = {}
            snapshot = self.state["index"].copy()
            for code, token in snapshot.items():
                data = await self.read(token)
                for rows in data.values():
                    for row in rows:
                        row.pop("_id", None)
                result[code] = data
            return {k: v for k, v in result.items() if snapshot[k] == self.state["index"].get(k)}
