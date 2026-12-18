"""Test fixtures: fake hardware so the machine logic runs without a Raspberry Pi.

The real `hal`, `picamera2` and `pyzbar` modules only exist on the Pi, so fake
versions are registered in sys.modules before vending_machine is imported.
"""
import importlib
import os
import sys
import types

import pytest

SRC = os.path.join(os.path.dirname(__file__), "..", "src")
sys.path.insert(0, os.path.abspath(SRC))


# ---------------- Fake hardware ----------------
class FakeLCD:
    def __init__(self):
        self.lines = {1: "", 2: ""}
        self.history = []

    def lcd_clear(self):
        self.lines = {1: "", 2: ""}

    def lcd_display_string(self, text, line):
        self.lines[line] = text
        self.history.append((line, text))

    def shown(self, text):
        return any(t == text for _, t in self.history)


class FakeRFID:
    def __init__(self):
        self.cards = []

    def read_id_no_block(self):
        return self.cards.pop(0) if self.cards else None


class FakeServo:
    def __init__(self):
        self.positions = []

    def init(self):
        pass

    def set_servo_position(self, pos):
        self.positions.append(pos)


class FakeBuzzer:
    def __init__(self):
        self.beep_count = 0

    def init(self):
        pass

    def beep(self, on, off, times):
        self.beep_count += times


class FakeClock:
    """Replaces time.time/time.sleep: sleeping advances the clock instantly."""

    def __init__(self):
        self.now = 0.0

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def _install_fakes():
    hw = types.SimpleNamespace(
        lcd=FakeLCD(), rfid=FakeRFID(), servo=FakeServo(), buzzer=FakeBuzzer()
    )

    hal = types.ModuleType("hal")
    lcd_mod = types.ModuleType("hal.hal_lcd")
    lcd_mod.lcd = lambda: hw.lcd
    rfid_mod = types.ModuleType("hal.hal_rfid_reader")
    rfid_mod.init = lambda: hw.rfid
    servo_mod = types.ModuleType("hal.hal_servo")
    servo_mod.init = hw.servo.init
    servo_mod.set_servo_position = hw.servo.set_servo_position
    buzzer_mod = types.ModuleType("hal.hal_buzzer")
    buzzer_mod.init = hw.buzzer.init
    buzzer_mod.beep = hw.buzzer.beep

    mods = {
        "hal": hal,
        "hal.hal_lcd": lcd_mod,
        "hal.hal_rfid_reader": rfid_mod,
        "hal.hal_servo": servo_mod,
        "hal.hal_buzzer": buzzer_mod,
        "hal.hal_keypad": types.ModuleType("hal.hal_keypad"),
        "hal.hal_input_switch": types.ModuleType("hal.hal_input_switch"),
        "hal.hal_moisture_sensor": types.ModuleType("hal.hal_moisture_sensor"),
    }
    for name, mod in mods.items():
        if name != "hal":
            setattr(hal, name.split(".")[1], mod)
        sys.modules[name] = mod

    picamera2 = types.ModuleType("picamera2")
    picamera2.Picamera2 = object
    pyzbar = types.ModuleType("pyzbar")
    pyzbar_pyzbar = types.ModuleType("pyzbar.pyzbar")
    pyzbar_pyzbar.decode = lambda frame: []
    pyzbar.pyzbar = pyzbar_pyzbar
    sys.modules.update(
        {"picamera2": picamera2, "pyzbar": pyzbar, "pyzbar.pyzbar": pyzbar_pyzbar}
    )
    return hw


@pytest.fixture
def machine(monkeypatch):
    """A freshly imported vending_machine with fake hardware and a fake clock."""
    hw = _install_fakes()
    sys.modules.pop("vending_machine", None)
    vm = importlib.import_module("vending_machine")

    clock = FakeClock()
    monkeypatch.setattr(vm.time, "time", clock.time)
    monkeypatch.setattr(vm.time, "sleep", clock.sleep)

    def press(*keys):
        for k in keys:
            vm.shared_keypad_queue.put(k)

    return types.SimpleNamespace(vm=vm, hw=hw, clock=clock, press=press)


@pytest.fixture
def client():
    from app import app

    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c
