"""Simulated MC3000 for tests."""

from dataclasses import replace

from custom_components.skyrc_mc3000 import protocol as p


class FakeClient:
    instances: list["FakeClient"] = []

    def __init__(self, device_getter, name, on_disconnect=None):
        self.connected = False
        self.slots = {
            0: p.SlotStatus(0, 6, 0, 0, 0, 0, 1280, 0, 0, 24, None, 0),
            1: p.SlotStatus(1, 0, 0, 0, 0, 0, 3710, 0, 0, 24, None, 0),
            2: p.SlotStatus(2, 0, 0, 0, 0, 0, 0, 0, 0, 24, None, 0),
            3: p.SlotStatus(3, 0, 0, 0, 0, 0, 0, 0, 0, 24, None, 0),
        }
        self.basic = p.BasicSettings(0, True, 0, False, 0, 11000)
        self.written: dict[int, p.ProfileParams] = {}
        self.started: list[int] = []
        self.basic_writes = 0
        self.live_voltage: dict[int, int] = {}  # real voltage, shown once a slot runs
        self.accept_modes = True
        # program the charger runs when it ignores our profile: (chem, mode, mA)
        self.stored: dict[int, tuple[int, int, int]] = {}
        self.ignore_write: set[int] = set()
        FakeClient.instances.append(self)

    async def connect(self):
        self.connected = True

    async def disconnect(self):
        self.connected = False

    async def get_status(self, slot):
        return replace(self.slots[slot])  # a reading, it does not change later

    async def get_basic(self):
        return p.BasicSettings(**self.basic.to_dict())

    async def set_basic(self, s):
        self.basic_writes += 1
        self.basic = s

    async def get_version(self):
        return {"firmware": "1.18", "hardware": "1.0"}

    async def get_curve(self, slot):
        return {"slot": slot, "interval_s": 60, "points_mv": [1200, 1300, 1400]}

    async def write_profile(self, slot, params):
        if slot in self.ignore_write:
            return None
        self.written[slot] = params
        self.stored[slot] = (int(params.chem), int(params.mode), params.charge_ma)
        return True

    async def start(self, mask):
        for s in range(4):
            if mask & (1 << s):
                self.started.append(s)
                st = self.slots[s]
                st.status = p.STATUS_CHARGE
                st.capacity_mah = 0
                if s in self.live_voltage:
                    st.voltage_mv = self.live_voltage[s]
                if s in self.stored and (self.accept_modes or s in self.ignore_write):
                    st.chem, st.mode, st.current_ma = self.stored[s]
                    if st.mode == p.Mode.DISCHARGE and s in self.written:
                        st.status, st.current_ma = p.STATUS_DISCHARGE, self.written[s].discharge_ma

    async def stop(self, mask):
        for s in range(4):
            if mask & (1 << s):
                self.slots[s].status = p.STATUS_STANDBY
