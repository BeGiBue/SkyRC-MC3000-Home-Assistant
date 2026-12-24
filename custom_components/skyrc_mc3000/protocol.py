"""SkyRC MC3000 BLE protocol (pure Python, no Home Assistant imports).

Protocol facts (frame layout, opcodes, field offsets) follow the reverse
engineering published in nietonchique/mc3000-mcp (Apache-2.0), which was
recovered from the official MC3000 Android app 4.1.2 and live-tested.
See NOTICE in the repository root.

All frames are 20 bytes: [0x0F, opcode, payload..., checksum].
The profile frame (0x11) is 40 bytes, written as two 20-byte chunks.
Checksum = sum of all bytes with the checksum byte zeroed, & 0xFF.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import IntEnum
from typing import Any

FRAME_LEN = 20
PROFILE_LEN = 40
CURVE_LEN = 245
HEADER = 0x0F


class Op(IntEnum):
    START = 0x05
    SET_PROFILE = 0x11
    STATUS = 0x55
    CURVE = 0x56
    VERSION = 0x57
    GET_BASIC = 0x61
    SET_BASIC = 0x63
    RESTORE_FACTORY = 0x65
    RESTORE_CALIBRATION = 0x66
    STOP = 0xFE


class Chem(IntEnum):
    LIION = 0
    LIFE = 1
    LIIO435 = 2
    NIMH = 3
    NICD = 4
    NIZN = 5
    ENELOOP = 6
    RAM = 7
    LTO = 8
    NAION = 9  # firmware with Na-ion support (manual V1.30)


CHEM_NAMES = {
    Chem.LIION: "Li-Ion",
    Chem.LIFE: "LiFePO4",
    Chem.LIIO435: "Li-Ion 4.35",
    Chem.NIMH: "NiMH",
    Chem.NICD: "NiCd",
    Chem.NIZN: "NiZn",
    Chem.ENELOOP: "Eneloop",
    Chem.RAM: "RAM",
    Chem.LTO: "LTO",
    Chem.NAION: "Na-Ion",
}

NI_CHEMS = {Chem.NIMH, Chem.NICD, Chem.ENELOOP}
LI_CHEMS = {Chem.LIION, Chem.LIFE, Chem.LIIO435}


class Mode(IntEnum):
    CHARGE = 0
    REFRESH = 1
    STORAGE = 2  # Li chemistries; "break-in" for Ni chemistries
    DISCHARGE = 3
    CYCLE = 4


# The charger numbers the programs it offers for a chemistry. NiZn has no
# break-in, so the later ones move up by one (seen in public issue #6: 3 ran a
# cycle, 4 did nothing). Only the bytes to and from the charger differ.
_NIZN_CODES = {Mode.DISCHARGE: 2, Mode.CYCLE: 3}
_NIZN_MODES = {code: mode for mode, code in _NIZN_CODES.items()}


def mode_code(chem: int, mode: int) -> int:
    """Number of a program as this chemistry needs it."""
    if chem != Chem.NIZN:
        return int(mode)
    if mode == Mode.STORAGE:
        raise ValueError("NiZn has neither storage nor break-in")
    return _NIZN_CODES.get(mode, int(mode))


# Cycle modes (non break-in)
CYCLE_C_D = 0
CYCLE_C_D_C = 1
CYCLE_D_C = 2
CYCLE_D_C_D = 3

STATUS_STANDBY = 0
STATUS_CHARGE = 1
STATUS_DISCHARGE = 2
STATUS_PAUSE = 3
STATUS_DONE = 4

STATUS_TEXT = {
    0: "standby",
    1: "charging",
    2: "discharging",
    3: "resting",
    4: "done",
    128: "input_volt_low",
    129: "input_volt_high",
    130: "adc_error",
    131: "adc_error",
    132: "connection_break",
    133: "check_volt",
    134: "capacity_cut",
    135: "time_cut",
    136: "system_temp_high",
    137: "battery_temp_high",
    138: "short_circuit",
    139: "reverse_polarity",
}

ERROR_TEXT_DE = {
    "input_volt_low": "Eingangsspannung zu niedrig",
    "input_volt_high": "Eingangsspannung zu hoch",
    "adc_error": "Messfehler im Lader",
    "connection_break": "Kontakt zum Akku unterbrochen",
    "check_volt": "Akkuspannung unplausibel",
    "capacity_cut": "Kapazitätsgrenze erreicht",
    "time_cut": "Zeitlimit erreicht",
    "system_temp_high": "Lader zu heiß",
    "battery_temp_high": "Akku zu heiß",
    "short_circuit": "Kurzschluss",
    "reverse_polarity": "Akku verpolt",
    "error": "Unbekannter Fehler",
}


def checksum(data: bytes | bytearray) -> int:
    return sum(data) & 0xFF


def _finish(buf: bytearray, idx: int | None = None) -> bytes:
    idx = len(buf) - 1 if idx is None else idx
    buf[idx] = 0
    buf[idx] = checksum(buf)
    return bytes(buf)


def frame(op: int, payload: bytes = b"") -> bytes:
    if len(payload) > FRAME_LEN - 3:
        raise ValueError("payload too long")
    buf = bytearray(FRAME_LEN)
    buf[0] = HEADER
    buf[1] = op
    buf[2 : 2 + len(payload)] = payload
    return _finish(buf)


def _check_slot(slot: int) -> None:
    if slot not in (0, 1, 2, 3):
        raise ValueError(f"invalid slot {slot}")


def cmd_status(slot: int) -> bytes:
    _check_slot(slot)
    return frame(Op.STATUS, bytes([slot]))


def cmd_curve(slot: int) -> bytes:
    _check_slot(slot)
    return frame(Op.CURVE, bytes([slot]))


def cmd_start(mask: int) -> bytes:
    if not 0 < mask <= 0x0F:
        raise ValueError("invalid slot mask")
    return frame(Op.START, bytes([mask]))


def cmd_stop(mask: int) -> bytes:
    if not 0 < mask <= 0x0F:
        raise ValueError("invalid slot mask")
    return frame(Op.STOP, bytes([mask]))


def cmd_get_basic() -> bytes:
    return frame(Op.GET_BASIC)


def cmd_version() -> bytes:
    return frame(Op.VERSION)


def _u8(value: int) -> int:
    value = int(value)
    if not 0 <= value <= 0xFF:
        raise ValueError(f"u8 out of range: {value}")
    return value


def _u16(buf: bytearray, pos: int, value: int) -> None:
    value = int(value)
    if not 0 <= value <= 0xFFFF:
        raise ValueError(f"u16 out of range: {value}")
    buf[pos] = value >> 8
    buf[pos + 1] = value & 0xFF


def _rd16(data: bytes, pos: int) -> int:
    return (data[pos] << 8) | data[pos + 1]


@dataclass(slots=True)
class BasicSettings:
    temp_unit: int
    beep: bool | int
    display: int
    screensaver: bool | int
    fan: int
    input_mv: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def valid_basic(settings):
    # MC3000 firmware 1.27, docs/ble-protocol-notes.md in nietonchique/mc3000-mcp.
    limits = {"temp_unit": (0, 1), "display": (0, 5), "fan": (0, 9), "input_mv": (10000, 13000)}
    return (settings.keys() == set(limits) | {"beep", "screensaver"}
            and all(type(settings[k]) is bool for k in ("beep", "screensaver"))
            and all(type(settings[k]) is int and lo <= settings[k] <= hi
                    for k, (lo, hi) in limits.items()))


def parse_basic(data: bytes) -> BasicSettings:
    if len(data) < FRAME_LEN:
        raise ValueError("short basic frame")
    return BasicSettings(
        temp_unit=data[2],
        beep=bool(data[3]) if data[3] <= 1 else data[3],
        display=data[4],
        screensaver=bool(data[5]) if data[5] <= 1 else data[5],
        fan=data[6],
        input_mv=_rd16(data, 7),
    )


def cmd_set_basic(s: BasicSettings) -> bytes:
    """Write all basic settings. Always start from values read via 0x61."""
    if not valid_basic(s.to_dict()):
        raise ValueError("Unsupported MC3000 settings")
    buf = bytearray(FRAME_LEN)
    buf[0] = HEADER
    buf[1] = Op.SET_BASIC
    buf[2] = s.temp_unit & 0xFF
    buf[3] = 1 if s.beep else 0
    buf[4] = s.display & 0xFF
    buf[5] = 1 if s.screensaver else 0
    buf[6] = s.fan & 0xFF
    _u16(buf, 7, s.input_mv)
    return _finish(buf)


@dataclass(slots=True)
class ProfileParams:
    """Every field of the 0x11 frame, explicit. Currents mA, voltages mV."""

    chem: int
    mode: int
    capacity_mah: int
    charge_ma: int
    discharge_ma: int
    charge_cut_mv: int
    discharge_cut_mv: int
    charge_term_ma: int
    discharge_term_ma: int
    charge_rest_min: int = 0
    cycle_count: int = 1
    cycle_mode: int = CYCLE_C_D_C
    delta_v_mv: int = 0
    trickle_ma: int = 0
    keep_mv: int = 0
    temp_cut_c: int = 45
    time_limit_min: int = 0
    discharge_rest_min: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def wrong_direction(mode: int, status: int) -> str | None:
    """The charger does the opposite of a plain charge or discharge."""
    if mode == Mode.DISCHARGE and status == STATUS_CHARGE:
        return "Lader lädt, statt zu entladen"
    if mode == Mode.CHARGE and status == STATUS_DISCHARGE:
        return "Lader entlädt, statt zu laden"
    return None


def build_profile(slot_mask: int, p: ProfileParams) -> bytes:
    if not 0 < slot_mask <= 0x0F:
        raise ValueError("invalid slot mask")
    buf = bytearray(PROFILE_LEN)
    buf[0] = HEADER
    buf[1] = Op.SET_PROFILE
    buf[2] = slot_mask
    buf[3] = _u8(p.chem)
    buf[4] = _u8(mode_code(p.chem, p.mode))
    _u16(buf, 5, p.capacity_mah)
    _u16(buf, 7, p.charge_ma)
    _u16(buf, 9, p.discharge_ma)
    _u16(buf, 11, p.charge_cut_mv)
    _u16(buf, 13, p.discharge_cut_mv)
    _u16(buf, 15, p.charge_term_ma)
    _u16(buf, 17, p.discharge_term_ma)
    buf[19] = _u8(p.charge_rest_min)
    buf[20] = _u8(p.cycle_count)
    buf[21] = _u8(p.cycle_mode)
    buf[22] = _u8(p.delta_v_mv)
    buf[23] = _u8(p.trickle_ma // 10)  # 10 mA units
    _u16(buf, 24, p.keep_mv)
    buf[26] = _u8(p.temp_cut_c)
    _u16(buf, 27, p.time_limit_min)
    buf[29] = _u8(p.discharge_rest_min)
    return _finish(buf, 39)


def split_profile(data: bytes) -> tuple[bytes, bytes]:
    if len(data) != PROFILE_LEN:
        raise ValueError("profile must be 40 bytes")
    return data[:20], data[20:]


@dataclass(slots=True)
class SlotStatus:
    slot: int
    chem: int
    mode: int
    count: int
    status: int
    time_s: int
    voltage_mv: int
    current_ma: int
    capacity_mah: int
    temp_c: int
    ir_mohm: int | None
    led: int
    mode_code: int | None = None  # as the charger sent it, see mode_code()
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def status_text(self) -> str:
        return STATUS_TEXT.get(self.status, "error")

    @property
    def is_error(self) -> bool:
        return self.status >= 128

    @property
    def is_working(self) -> bool:
        return self.status in (STATUS_CHARGE, STATUS_DISCHARGE, STATUS_PAUSE)

    @property
    def stale(self) -> bool:
        """Standby after a run: the charger repeats the last run's values.

        Seen on firmware 1.25: voltage, capacity and temperature stay frozen
        in standby even when the battery is swapped. Only while a slot works
        or reports "done" are the values live.
        """
        return self.status == STATUS_STANDBY and self.capacity_mah > 0

    @property
    def occupied(self) -> bool:
        return self.stale or self.voltage_mv >= 300

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["status_text"] = self.status_text
        d["is_error"] = self.is_error
        d["is_working"] = self.is_working
        d["occupied"] = self.occupied
        d["stale"] = self.stale
        return d


def parse_status(data: bytes) -> SlotStatus:
    if len(data) < FRAME_LEN or data[1] != Op.STATUS:
        raise ValueError("not a status frame")
    ir = _rd16(data, 16)
    return SlotStatus(
        slot=data[2],
        chem=data[3],
        mode=int(_NIZN_MODES.get(data[4], data[4])) if data[3] == Chem.NIZN else data[4],
        count=data[5],
        status=data[6],
        time_s=_rd16(data, 7),
        voltage_mv=_rd16(data, 9),
        current_ma=_rd16(data, 11),
        capacity_mah=_rd16(data, 13),
        temp_c=data[15],
        ir_mohm=None if ir in (0, 1, 0xFFFF) else ir,
        led=data[18],
        mode_code=data[4],
    )


def parse_curve(data: bytes) -> dict[str, Any]:
    if len(data) < CURVE_LEN:
        raise ValueError("short curve")
    interval_s = _rd16(data, 3)
    points: list[int] = []
    for i in range(5, CURVE_LEN - 1, 2):
        v = _rd16(data, i)
        if v == 0:
            break
        points.append(v)
    return {"slot": data[2], "interval_s": interval_s, "points_mv": points}


def parse_version(data: bytes) -> dict[str, str]:
    fw = (data[14] * 100 + data[15]) / 100
    hw = data[16] / 10
    return {"firmware": f"{fw:.2f}", "hardware": f"{hw:.1f}"}


def is_ack(data: bytes, op: int, mask: int | None = None) -> bool | None:
    """True for an ACK of `op`, None if `data` is not one.

    The charger answers `0f <op> <byte 2 of the request> f0 ff ff ...`, so
    byte 2 is the echoed slot mask, not a result code (firmware 1.27, see
    the reverse notes of mc3000-mcp). An ACK for another slot mask is no
    answer to this request.
    """
    if len(data) >= 3 and data[0] == HEADER and data[1] == op:
        if mask is not None and data[2] != mask:
            return None
        return True
    return None
