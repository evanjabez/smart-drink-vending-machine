"""Hardware-independent tests for the vending machine logic (test plan TC1-TC19, TC23-TC24)."""
import inspect

from drinks import DRINKS


# ---------------- Menu and selection ----------------
def test_tc01_startup_menu_strings(machine):
    src = inspect.getsource(machine.vm.main)
    assert '"1.Order Drink"' in src
    assert '"2.Online Order"' in src


def test_tc02_menu_navigation_cycles_and_selects(machine):
    # next, next, back, then select -> second drink
    machine.press("#", "#", "*", 0)
    assert machine.vm.display_menu() == DRINKS[1]


def test_tc02_menu_wraps_around_backwards(machine):
    machine.press("*", 0)
    assert machine.vm.display_menu() == DRINKS[-1]


def test_tc03_direct_selection_by_number(machine):
    machine.press(3)
    assert machine.vm.select_drink() == DRINKS[3]


def test_tc04_confirm_selection_accepts_hash(machine):
    machine.press("#")
    assert machine.vm.confirm_selection() is True
    assert machine.hw.lcd.shown("To confirm: '#'")
    assert machine.hw.lcd.shown("Confirmed!")


def test_tc04_confirm_selection_back_cancels(machine):
    machine.press("*")
    assert machine.vm.confirm_selection() is False


# ---------------- Payment ----------------
def test_tc05_payment_routes_to_card(machine, monkeypatch):
    monkeypatch.setattr(machine.vm, "pay_card", lambda: True)
    machine.press(5)
    assert machine.vm.process_payment() is True


def test_tc06_payment_routes_to_qr(machine, monkeypatch):
    monkeypatch.setattr(machine.vm, "pay_qr", lambda: True)
    machine.press(6)
    assert machine.vm.process_payment() is True


def test_tc07_invalid_payment_option_fails(machine):
    machine.press(9)
    assert machine.vm.process_payment() is False
    assert machine.hw.lcd.shown("Payment Failed")


def test_tc08_dispense_shows_message_and_moves_servo(machine):
    machine.vm.dispense_drink("Fanta")
    assert machine.hw.lcd.shown("Dispensing...")
    assert machine.hw.lcd.shown("Fanta")
    assert machine.hw.servo.positions == [90, 0]


def test_tc09_card_payment_accepts_valid_card(machine):
    machine.hw.rfid.cards = ["765343767958"]
    assert machine.vm.pay_card() is True


def test_tc10_card_payment_rejects_invalid_card(machine):
    machine.hw.rfid.cards = ["111111111111"]
    assert machine.vm.pay_card() is False
    assert machine.hw.lcd.shown("Invalid Card")


def test_tc11_payment_failed_message(machine):
    machine.vm.show_payment_failed()
    assert machine.hw.lcd.shown("Payment Failed")


# ---------------- Staff access ----------------
def test_tc12_code_entry_collects_four_digits(machine):
    machine.press(1, 2, 3, 4)
    assert machine.vm.get_user_code() == "1234"


def test_tc12_code_entry_back_cancels(machine):
    machine.press(1, "*")
    assert machine.vm.get_user_code() is None


def test_tc13_technician_code(machine):
    assert machine.vm.verify_code("1234") == (True, "Technician")


def test_tc14_supplier_code(machine):
    assert machine.vm.verify_code("5678") == (True, "Supplier")


def test_tc15_unknown_code_rejected(machine):
    assert machine.vm.verify_code("0000") == (False, None)


def test_tc16_valid_code_unlocks_without_alarm(machine):
    machine.press(1, 2, 3, 4)
    assert machine.vm.authenticate() is True
    assert machine.hw.lcd.shown("Access Granted")
    assert machine.hw.servo.positions == [90, 0]
    assert machine.hw.buzzer.beep_count == 0


def test_tc17_three_invalid_codes_lock_system(machine):
    machine.press(0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2)
    assert machine.vm.authenticate() is False
    assert machine.vm.system_locked is True
    assert machine.hw.lcd.shown("Access Denied")
    assert machine.hw.buzzer.beep_count > 0


def test_tc18_wrong_recovery_key_stays_locked(machine):
    machine.vm.system_locked = True
    machine.press(0, 0, 0, 0)
    assert machine.vm.authenticate() is False
    assert machine.vm.system_locked is True


def test_tc19_recovery_key_unlocks(machine):
    machine.vm.system_locked = True
    machine.press(6, 7, 6, 7, 1, 2, 3, 4)
    assert machine.vm.authenticate() is True
    assert machine.vm.system_locked is False


# ---------------- Online order ----------------
def test_online_order_dispenses_valid_qr(machine, monkeypatch):
    monkeypatch.setattr(machine.vm, "scan_qr", lambda timeout=30: "ORD1234|Sprite")
    machine.vm.online_order()
    assert machine.hw.lcd.shown("ORD1234")
    assert machine.hw.servo.positions == [90, 0]


def test_online_order_rejects_unknown_drink(machine, monkeypatch):
    monkeypatch.setattr(machine.vm, "scan_qr", lambda timeout=30: "ORD1234|Beer")
    machine.vm.online_order()
    assert machine.hw.lcd.shown("Unknown drink")
    assert machine.hw.servo.positions == []


# ---------------- Non-functional ----------------
def test_tc23_nfr01_card_payment_times_out_at_10s(machine):
    assert machine.vm.pay_card() is False
    assert 10 <= machine.clock.now < 13  # 10 s timeout + 2 s "Timeout" message
    assert machine.hw.lcd.shown("Timeout")


def test_tc24_nfr03_lockout_needs_exactly_three_failures(machine):
    machine.press(0, 0, 0, 0, 1, 1, 1, 1, 1, 2, 3, 4)
    assert machine.vm.authenticate() is True
    assert machine.vm.system_locked is False
