"""Testskript für den Laptop: MC3000 per Bluetooth finden, auslesen, optional einen Schacht testen.

Aufruf:
    pip install bleak
    python tools/mc3000_test.py               # suchen und alle Schächte auslesen
    python tools/mc3000_test.py --start 1     # Schacht 1: Eneloop-AA-Profil, 0,5 A laden
    python tools/mc3000_test.py --stop 1      # Schacht 1 stoppen
    python tools/mc3000_test.py --scan        # alle Bluetooth-LE-Geräte auflisten
    python tools/mc3000_test.py --probe       # namenlose Geräte auf den MC3000-Dienst prüfen
    python tools/mc3000_test.py --beep aus    # Signaltöne aus (oder: an), prüft die übrigen Einstellungen
    python tools/mc3000_test.py --profiles 1  # alle Profile für den Akku in Schacht 1 schreiben, nichts starten
    python tools/mc3000_test.py --kurztest 1  # Kapazitätstest 10 s laufen lassen und stoppen
    python tools/mc3000_test.py --watch       # 90 s lang alle Schächte beobachten

Vorher die SkyRC-App schließen und Home Assistant nicht mit dem Lader verbinden:
der MC3000 nimmt nur eine Bluetooth-Verbindung an.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import sys
from pathlib import Path

from bleak import BleakClient, BleakScanner

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "custom_components/skyrc_mc3000"
# Load protocol.py and rules.py without Home Assistant: register an empty
# package so the relative imports resolve, but skip its __init__.py.
pkg = importlib.util.module_from_spec(
    importlib.util.spec_from_loader("mc3000pkg", loader=None, is_package=True)
)
pkg.__path__ = [str(PKG)]
sys.modules["mc3000pkg"] = pkg
p = importlib.import_module("mc3000pkg.protocol")
rules = importlib.import_module("mc3000pkg.rules")

CHAR = "0000ffe1-0000-1000-8000-00805f9b34fb"
NAMES = ("SimpleBLEPeripheral", "Charger", "HitecCharger")


SERVICE = "0000ffe0-0000-1000-8000-00805f9b34fb"


async def find(show_all: bool = False) -> str:
    print("Suche Bluetooth-LE-Geräte (15 s) …")
    found = await BleakScanner.discover(timeout=15, return_adv=True)
    hits = []
    rows = []
    for dev, adv in found.values():
        name = adv.local_name or dev.name or ""
        uuids = [u.lower() for u in adv.service_uuids]
        is_hit = any(n in name for n in NAMES) or SERVICE in uuids
        rows.append((adv.rssi, name or "(ohne Namen)", dev.address, "FFE0" if SERVICE in uuids else "", is_hit))
        if is_hit:
            hits.append((adv.rssi, dev.address, name))
    if show_all or not hits:
        print(f"{len(rows)} BLE-Geräte gefunden:")
        for rssi, name, addr, svc, hit in sorted(rows, reverse=True):
            print(f"  {rssi:4d} dBm  {addr}  {name:<28} {svc} {'<- MC3000?' if hit else ''}")
    if not hits:
        if not rows:
            sys.exit("Gar keine BLE-Geräte gefunden: Bluetooth am Laptop aus, kein BLE-fähiger Adapter oder keine Berechtigung.")
        sys.exit("Kein MC3000 erkannt. Lader an? SkyRC-App geschlossen? Wenn er oben mit anderem Namen steht: --address <Adresse>")
    rssi, address, name = max(hits)
    print(f"Gefunden: {name or '(ohne Namen)'} {address} ({rssi} dBm)")
    return address


class Conn:
    def __init__(self, client: BleakClient) -> None:
        self.c = client
        self.q: asyncio.Queue[bytes] = asyncio.Queue()

    async def open(self) -> None:
        await self.c.start_notify(CHAR, lambda _s, d: self.q.put_nowait(bytes(d)))

    async def ask(self, frame: bytes, op: int, slot: int | None = None) -> bytes:
        while not self.q.empty():
            self.q.get_nowait()
        await self.c.write_gatt_char(CHAR, frame, response=False)
        while True:
            d = await asyncio.wait_for(self.q.get(), 3)
            if len(d) >= 20 and d[1] == op and (slot is None or d[2] == slot):
                return d

    async def send(self, frame: bytes) -> None:
        await self.c.write_gatt_char(CHAR, frame, response=False)


def confirm_voltage(st) -> bool:
    shown = f"{st.voltage_mv / 1000:.2f}".replace(".", ",")
    ans = input(f"Bluetooth meldet für Schacht {st.slot + 1}: {shown} V. Zeigt das Display des Laders denselben Wert (±0,05 V)? [j/N] ")
    return ans.strip().lower() == "j"


def show(st) -> str:
    return (
        f"Schacht {st.slot + 1}: {st.status_text:<12} {st.voltage_mv / 1000:5.2f} V "
        f"{st.current_ma:5d} mA {st.capacity_mah:5d} mAh {st.temp_c:3d} °C "
        f"Typ {p.CHEM_NAMES.get(st.chem, st.chem)} Modus {st.mode} (Nummer am Lader {st.mode_code})"
    )


async def probe(limit: int) -> None:
    """Connect briefly to unnamed devices and look for the MC3000 service FFE0."""
    print("Suche Bluetooth-LE-Geräte (15 s) …")
    found = await BleakScanner.discover(timeout=15, return_adv=True)
    cands = sorted(
        ((adv.rssi, dev) for dev, adv in found.values() if not (adv.local_name or dev.name) and adv.rssi > -90),
        key=lambda x: x[0],
        reverse=True,
    )[:limit]
    print(f"Prüfe {len(cands)} namenlose Geräte, je bis zu 10 s …")
    hits = []
    for rssi, dev in cands:
        try:
            async with asyncio.timeout(10):
                async with BleakClient(dev) as c:
                    uuids = {s.uuid.lower() for s in c.services}
                    chars = {ch.uuid.lower() for s in c.services for ch in s.characteristics}
                    ok = SERVICE in uuids and CHAR in chars
                    print(f"  {dev.address} ({rssi} dBm): {'MC3000-Dienst gefunden' if ok else 'nein'}")
                    if ok:
                        hits.append(dev.address)
        except Exception as err:  # noqa: BLE001
            print(f"  {dev.address} ({rssi} dBm): keine Verbindung ({err.__class__.__name__})")
    if hits:
        print("\nKandidat(en):", ", ".join(hits))
        print(f"Weiter mit: python tools/mc3000_test.py --address {hits[0]}")
    else:
        print("\nKein Gerät mit MC3000-Dienst. Ist der Lader noch mit dem Handy verbunden?")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--address")
    ap.add_argument("--start", type=int, choices=[1, 2, 3, 4])
    ap.add_argument("--stop", type=int, choices=[1, 2, 3, 4])
    ap.add_argument("--scan", action="store_true", help="nur alle BLE-Geräte auflisten")
    ap.add_argument("--beep", choices=["an", "aus"], help="Signaltöne schalten und prüfen")
    ap.add_argument("--profiles", type=int, choices=[1, 2, 3, 4], help="alle Profile für den Akku im Schacht schreiben und prüfen, ohne zu starten")
    ap.add_argument("--watch", type=int, nargs="?", const=90, help="alle Schächte alle 2 s auslesen (Sekunden, Standard 90)")
    ap.add_argument("--kurztest", type=int, choices=[1, 2, 3, 4], help="Kapazitätstest-Profil schreiben, 10 s laufen lassen, stoppen")
    ap.add_argument("--probe", type=int, nargs="?", const=15, help="namenlose Geräte auf den MC3000-Dienst prüfen")
    args = ap.parse_args()
    if args.probe:
        await probe(args.probe)
        return
    if args.scan:
        await find(show_all=True)
        return
    address = args.address or await find()
    # BlueZ (Linux) only connects to devices seen in a recent scan
    print(f"Suche {address} …")
    device = await BleakScanner.find_device_by_address(address, timeout=20)
    if device is None:
        sys.exit(f"{address} ist gerade nicht sichtbar. Ist der Lader noch mit dem Handy verbunden?")

    async with BleakClient(device, timeout=20) as client:
        conn = Conn(client)
        await conn.open()
        print("Version:", p.parse_version(await conn.ask(p.cmd_version(), p.Op.VERSION)))
        basic = p.parse_basic(await conn.ask(p.cmd_get_basic(), p.Op.GET_BASIC))
        print("Grundeinstellungen:", basic.to_dict())
        for s in range(4):
            print(show(p.parse_status(await conn.ask(p.cmd_status(s), p.Op.STATUS, s))))

        if args.beep:
            new = p.BasicSettings(**basic.to_dict())
            new.beep = args.beep == "an"
            await conn.send(p.cmd_set_basic(new))
            await asyncio.sleep(0.8)
            after = p.parse_basic(await conn.ask(p.cmd_get_basic(), p.Op.GET_BASIC))
            print("Danach:", after.to_dict())
            changed = {k for k in basic.to_dict() if k != "input_mv" and getattr(after, k) != getattr(basic, k)}
            if changed == ({"beep"} if basic.beep != new.beep else set()) and after.beep == new.beep:
                print("Signaltöne OK, sonst nichts verändert.")
            else:
                print(f"ACHTUNG: geänderte Felder {sorted(changed)}. Bitte melden.")

        if args.watch:
            print(f"Lese {args.watch} s lang alle 2 s. Jetzt Akkus herausnehmen und wieder einlegen.")
            loop = asyncio.get_running_loop()
            end = loop.time() + args.watch
            while loop.time() < end:
                parts = []
                for s_ in range(4):
                    st = p.parse_status(await conn.ask(p.cmd_status(s_), p.Op.STATUS, s_))
                    parts.append(f"S{s_ + 1} {st.status_text[:6]:<6} {st.voltage_mv / 1000:4.2f}V {st.capacity_mah:4d}mAh")
                print(f"{int(end - loop.time()):3d}s  " + " | ".join(parts))
                await asyncio.sleep(2)

        if args.profiles:
            slot = args.profiles - 1
            st = p.parse_status(await conn.ask(p.cmd_status(slot), p.Op.STATUS, slot))
            if st.is_working:
                sys.exit("Abbruch: Schacht läuft.")
            if not confirm_voltage(st):
                sys.exit("Abbruch: Bluetooth-Wert stimmt nicht mit dem Display überein.")
            fam = next((f for f, (lo, hi) in rules.VOLTAGE_WINDOW.items() if lo <= st.voltage_mv <= hi), None)
            model = {"ni": "AA", "li": "18"}.get(fam)
            if model is None:
                sys.exit(f"{st.voltage_mv / 1000:.2f} V: bitte eine Eneloop AA oder einen 18650 einlegen.")
            m = rules.MODELS[model]
            print(f"Akku erkannt als {m.label}. Schreibe jedes Profil, liest zurück, startet nichts.")
            ok = True
            for action in rules.FAMILY_ACTIONS[m.family]:
                prm = rules.compute_params(m, m.default_mah, action)
                first, second = p.split_profile(p.build_profile(1 << slot, prm))
                await conn.send(p.cmd_stop(1 << slot))
                await asyncio.sleep(0.5)
                await conn.send(first)
                await asyncio.sleep(0.05)
                await conn.send(second)
                await asyncio.sleep(0.8)
                st = p.parse_status(await conn.ask(p.cmd_status(slot), p.Op.STATUS, slot))
                good = st.chem == prm.chem and st.mode == prm.mode
                ok &= good
                print(f"  {rules.ACTION_LABEL[action]:<15} Typ {st.chem}/{int(prm.chem)} Modus {st.mode}/{int(prm.mode)}  {'OK' if good else 'NICHT übernommen'}")
            if not ok:
                print("\nProbiere Varianten für den Kapazitätstest:")
                base = rules.compute_params(m, m.default_mah, rules.ACTION_TEST)
                variants = [
                    ("Zyklus L>E>L, Schlussstrom = Ladestrom", {}),
                    ("Zyklus L>E (wie SkyRC-App)", {"cycle_mode": p.CYCLE_C_D}),
                    ("Zyklus L>E>L, Schlussstrom 50 mA", {"charge_term_ma": 50}),
                    ("Zyklus L>E>L, Pausen 30/60 min", {"charge_rest_min": 30, "discharge_rest_min": 60}),
                    ("Zyklus L>E>L, Zeitlimit 1440 min", {"time_limit_min": 1440}),
                    ("Refresh-Modus", {"mode": p.Mode.REFRESH, "charge_rest_min": 30, "discharge_rest_min": 60}),
                ]
                if m.family == rules.FAMILY_NI:
                    variants.append(("Zyklus als Typ NiMH statt Eneloop", {"chem": p.Chem.NIMH}))
                for label, change in variants:
                    prm = p.ProfileParams(**{**base.to_dict(), **change})
                    first, second = p.split_profile(p.build_profile(1 << slot, prm))
                    await conn.send(p.cmd_stop(1 << slot))
                    await asyncio.sleep(0.5)
                    await conn.send(first)
                    await asyncio.sleep(0.05)
                    await conn.send(second)
                    await asyncio.sleep(0.8)
                    st = p.parse_status(await conn.ask(p.cmd_status(slot), p.Op.STATUS, slot))
                    good = st.chem == prm.chem and st.mode == prm.mode
                    print(f"  {label:<42} Typ {st.chem} Modus {st.mode}  {'OK' if good else 'nein'}")
            print("Alle Profile übernommen." if ok else "Bitte die ganze Ausgabe schicken.")
            print("Gestartet wurde nichts. Am Lader steht das zuletzt geschriebene Profil.")

        if args.kurztest:
            slot = args.kurztest - 1
            mask = 1 << slot
            st = p.parse_status(await conn.ask(p.cmd_status(slot), p.Op.STATUS, slot))
            print("Vorher:      ", show(st))
            if st.is_working:
                sys.exit("Abbruch: Schacht läuft.")
            if not confirm_voltage(st):
                sys.exit("Abbruch: Bluetooth-Wert stimmt nicht mit dem Display überein.")
            fam = next((f for f, (lo, hi) in rules.VOLTAGE_WINDOW.items() if lo <= st.voltage_mv <= hi), None)
            model = {"ni": "AA", "li": "18"}.get(fam)
            if model is None:
                sys.exit("Kein passender Akku erkannt.")
            m = rules.MODELS[model]
            prm = rules.compute_params(m, m.default_mah, rules.ACTION_TEST)
            if input(f"{m.label}: Kapazitätstest-Profil schreiben, 10 s laufen lassen, dann stoppen? [j/N] ").lower() != "j":
                return
            first, second = p.split_profile(p.build_profile(mask, prm))
            await conn.send(p.cmd_stop(mask))
            await asyncio.sleep(0.5)
            await conn.send(first)
            await asyncio.sleep(0.05)
            await conn.send(second)
            await asyncio.sleep(1.0)
            print("Geschrieben: ", show(p.parse_status(await conn.ask(p.cmd_status(slot), p.Op.STATUS, slot))))
            await conn.send(p.cmd_start(mask))
            for i in range(5):
                await asyncio.sleep(2)
                print(f"Läuft {2 * (i + 1):2d} s:  ", show(p.parse_status(await conn.ask(p.cmd_status(slot), p.Op.STATUS, slot))))
            await conn.send(p.cmd_stop(mask))
            await asyncio.sleep(1.0)
            print("Gestoppt:    ", show(p.parse_status(await conn.ask(p.cmd_status(slot), p.Op.STATUS, slot))))
            print(f"Erwartet: Typ {p.CHEM_NAMES[prm.chem]}, Modus {int(prm.mode)}, erst {prm.charge_ma} mA laden.")

        if args.stop:
            await conn.send(p.cmd_stop(1 << (args.stop - 1)))
            print(f"Schacht {args.stop} gestoppt.")

        if args.start:
            slot = args.start - 1
            st = p.parse_status(await conn.ask(p.cmd_status(slot), p.Op.STATUS, slot))
            if not 500 <= st.voltage_mv <= 1550:
                sys.exit(f"Abbruch: {st.voltage_mv / 1000:.2f} V ist kein NiMH-Akku. Bitte eine Eneloop AA einlegen.")
            if st.is_working:
                sys.exit("Abbruch: Schacht läuft schon.")
            if not confirm_voltage(st):
                sys.exit("Abbruch: Bluetooth-Wert stimmt nicht mit dem Display überein.")
            params = p.ProfileParams(
                chem=p.Chem.ENELOOP, mode=p.Mode.CHARGE, capacity_mah=2280,
                charge_ma=500, discharge_ma=400, charge_cut_mv=1650, discharge_cut_mv=1000,
                charge_term_ma=50, discharge_term_ma=400, delta_v_mv=3, trickle_ma=10,
                keep_mv=1000, temp_cut_c=45,
            )
            if input(f"Schacht {args.start}: Eneloop laden mit 0,5 A schreiben und starten? [j/N] ").lower() != "j":
                return
            first, second = p.split_profile(p.build_profile(1 << slot, params))
            await conn.send(p.cmd_stop(1 << slot))
            await asyncio.sleep(0.5)
            await conn.send(first)
            await asyncio.sleep(0.05)
            await conn.send(second)
            await asyncio.sleep(0.8)
            st = p.parse_status(await conn.ask(p.cmd_status(slot), p.Op.STATUS, slot))
            if st.chem != p.Chem.ENELOOP or st.mode != p.Mode.CHARGE:
                sys.exit(f"Profil nicht übernommen (Typ {st.chem}, Modus {st.mode}). Bitte melden.")
            print("Profil übernommen.")
            await conn.send(p.cmd_start(1 << slot))
            for _ in range(6):
                await asyncio.sleep(5)
                print(show(p.parse_status(await conn.ask(p.cmd_status(slot), p.Op.STATUS, slot))))
            print(f"Läuft weiter. Stoppen am Gerät oder mit --stop {args.start}.")


if __name__ == "__main__":
    asyncio.run(main())
