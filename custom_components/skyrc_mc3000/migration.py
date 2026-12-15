"""One-time K3 snapshot. Call in an executor before opening the legacy stores."""

import json
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZIP_STORED, ZipFile
import os


def snapshot_legacy(main: Path, curves: Path) -> Path | None:
    """Preserve both original HA envelopes, including absence of either file."""
    sources = {}
    fingerprint = sha256()
    for path in (main, curves):
        try:
            content = path.read_bytes()
        except FileNotFoundError:
            continue
        sources[path.name] = content
        fingerprint.update(path.name.encode() + b"\0" + sha256(content).digest())
    if not sources:
        return None

    target = main.with_name(f"{main.name}.pre-k3-{fingerprint.hexdigest()}.zip")

    def verify(path: Path) -> None:
        with ZipFile(path) as archive:
            if archive.namelist() != list(sources) or any(
                archive.read(name) != data for name, data in sources.items()
            ):
                raise ValueError("K3-Sicherung stimmt nicht mit den Originaldateien überein")

    if not target.exists():
        with NamedTemporaryFile(dir=main.parent, prefix=".k3-") as temp:
            with ZipFile(temp, "w", compression=ZIP_STORED) as archive:
                for name, content in sources.items():
                    archive.writestr(name, content)
            temp.flush()
            os.fsync(temp.fileno())
            verify(Path(temp.name))
            try:
                os.link(temp.name, target)
            except FileExistsError:
                pass  # Concurrent writer. Verify its copy below.
    verify(target)
    return target


def prepare_history(main: Path, curves: Path, stored: dict, logs: dict) -> dict:
    """Stage only the last result per cell after verifying the rollback data."""
    backup = snapshot_legacy(main, curves)
    if backup is None:
        raise ValueError("Keine Sicherung der vorhandenen Daten")
    with ZipFile(backup) as archive:
        if json.loads(archive.read(main.name))["data"] != stored:
            raise ValueError("Akkudaten stimmen nicht mit der Sicherung überein")
        saved_logs = (json.loads(archive.read(curves.name))["data"]
                      if curves.name in archive.namelist() else {})
        if saved_logs != logs:
            raise ValueError("Kurven stimmen nicht mit der Sicherung überein")
    cells = {}
    for code, cell in stored.get("cells", {}).items():
        copy = dict(cell)
        if "history" in cell:
            history = cell["history"]
            if not isinstance(history, list):
                raise ValueError("Unbekanntes Verlaufsformat")
            if cell.get("ir"):
                copy["ir_ts"] = resistance_dates(cell)
            copy["history"] = history[-1:]
        cells[code] = copy
    return {**stored, "cells": cells, "single_result": True}


def resistance_dates(cell: dict) -> list:
    """Align the surviving suffix of completed runs with the original IR series."""
    values = cell.get("ir", [])
    dates = list(cell.get("ir_ts", []))
    if len(dates) < len(values):
        dates.extend([None] * (len(values) - len(dates)))
    # A failed or stopped run can report IR but never appended it to the series.
    index = len(values)
    for row in reversed(cell.get("history", [])):
        if row.get("result") != "done" or not row.get("ir"):
            continue
        if not index or values[index - 1] != row["ir"]:
            break
        index -= 1
        if not dates[index] and row.get("ts"):
            dates[index] = row["ts"]
    return dates


def protect_legacy(main: Path, curves: Path) -> None:
    """Inspect the main envelope without letting Store rename damaged files."""
    try:
        envelope = json.loads(main.read_bytes())
    except FileNotFoundError:
        if not curves.exists():
            return
        envelope = {"data": {}}
    except (ValueError, UnicodeError):
        snapshot_legacy(main, curves)
        raise
    if "curve_archive" in envelope["data"]:
        return
    # This runs only before the switch. Snapshot first, then validate the
    # combined file before passing it to HA's automatic recovery mechanism.
    try:
        snapshot_legacy(main, curves)
    except (OSError, ValueError, BadZipFile):
        # Valid legacy files can still be used. prepare_history requires a
        # verified snapshot before any changes and will retry or fall back.
        pass
    if curves.exists():
        json.loads(curves.read_bytes())["data"]
