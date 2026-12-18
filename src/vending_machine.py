import time
import queue
from threading import Thread
from picamera2 import Picamera2
from pyzbar.pyzbar import decode

from hal import hal_lcd as LCD
from hal import hal_keypad as keypad
from hal import hal_servo as servo
from hal import hal_buzzer as buzzer
from hal import hal_rfid_reader as rfid_reader
from hal import hal_input_switch as switch
from hal import hal_moisture_sensor as moisture_sensor

# ---------------- Hardware Init ----------------
lcd = LCD.lcd()
rfid = rfid_reader.init()
servo.init()
buzzer.init()

picam2 = None

shared_keypad_queue = queue.Queue()

machine_locked = False
moisture_detected = False


def key_pressed(key):
    shared_keypad_queue.put(key)


def get_key_blocking(timeout=None):
    while machine_locked:
        time.sleep(0.1)

    try:
        return shared_keypad_queue.get(timeout=timeout)
    except queue.Empty:
        return None


# ---------------- Camera ----------------
def init_camera():
    global picam2
    try:
        picam2 = Picamera2()
        picam2.start()
        time.sleep(2)  # let the sensor warm up
        print("Camera initialized")
        return True
    except Exception as e:
        print("Camera failed:", e)
        return False


def scan_qr(timeout=30):
    start = time.time()
    while time.time() - start < timeout:
        frame = picam2.capture_array()
        results = decode(frame)

        if results:
            data = results[0].data.decode('utf-8')
            return data

        time.sleep(0.1)

    return None


def close_camera():
    global picam2
    if picam2 is not None:
        picam2.stop()
        picam2 = None


# ---------------- Drink Menu ----------------
from drinks import DRINKS  # shared with the web app


def display_menu():
    current = 0

    lcd.lcd_clear()
    lcd.lcd_display_string("#:Next *:Back", 1)
    lcd.lcd_display_string("0:Select", 2)
    time.sleep(3)

    while True:
        lcd.lcd_clear()
        lcd.lcd_display_string(f"Drink {current+1}/{len(DRINKS)}", 1)
        lcd.lcd_display_string(DRINKS[current], 2)

        keyvalue = get_key_blocking()

        if keyvalue == '#':
            current = (current + 1) % len(DRINKS)
        elif keyvalue == '*':
            current = (current - 1) % len(DRINKS)
        elif keyvalue == 0:
            return DRINKS[current]


def select_drink():
    while True:
        lcd.lcd_clear()
        lcd.lcd_display_string("Select drink:", 1)
        lcd.lcd_display_string("Enter a number", 2)

        keyvalue = get_key_blocking()

        if keyvalue is None:
            continue

        if isinstance(keyvalue, int) and 0 <= keyvalue <= 9:
            drink_name = DRINKS[keyvalue]
            lcd.lcd_clear()
            lcd.lcd_display_string("Drink selected:", 1)
            lcd.lcd_display_string(drink_name, 2)
            time.sleep(2)
            return drink_name
        else:
            lcd.lcd_clear()
            lcd.lcd_display_string("Invalid number", 1)
            time.sleep(2)


def confirm_selection():
    lcd.lcd_clear()
    lcd.lcd_display_string("To confirm: '#'", 1)
    lcd.lcd_display_string("Back: '*'", 2)
    time.sleep(2)

    while True:
        keyvalue = get_key_blocking()

        if keyvalue == '#':
            lcd.lcd_clear()
            lcd.lcd_display_string("Confirmed!", 1)
            time.sleep(2)
            return True
        elif keyvalue == '*':
            lcd.lcd_clear()
            return False


# ---------------- Payment ----------------
def show_payment_menu():
    lcd.lcd_clear()
    lcd.lcd_display_string("Payment: 5.Card", 1)
    lcd.lcd_display_string("6.QR", 2)


def pay_card():
    # Tap-to-pay via card/RFID
    lcd.lcd_clear()
    lcd.lcd_display_string("Tap your card", 1)

    VALID_CARD_ID = "765343767958"

    start = time.time()
    while time.time() - start < 10:
        read_card = rfid.read_id_no_block()

        if read_card is not None:
            if str(read_card) == VALID_CARD_ID:
                print("Card ID:", read_card)
                return True
            else:
                lcd.lcd_clear()
                lcd.lcd_display_string("Invalid Card", 1)
                time.sleep(2)
                lcd.lcd_clear()
                lcd.lcd_display_string("Tap your card", 1)

        time.sleep(0.1)

    lcd.lcd_clear()
    lcd.lcd_display_string("Timeout", 1)
    time.sleep(2)
    return False


def pay_qr():
    lcd.lcd_clear()
    lcd.lcd_display_string("Scan QR code", 1)
    print("Show payment QR code to camera now...")

    qr_result = scan_qr(timeout=30)

    if qr_result is not None:
        print("QR detected:", qr_result)
        return True

    print("No QR detected within timeout")
    return False


def show_payment_failed():
    lcd.lcd_clear()
    lcd.lcd_display_string("Payment Failed", 1)
    time.sleep(2)


def process_payment():
    show_payment_menu()
    user_input = get_key_blocking()

    payment_valid = False

    if user_input == 5:
        payment_valid = pay_card()
    elif user_input == 6:
        payment_valid = pay_qr()

    if payment_valid:
        lcd.lcd_clear()
        lcd.lcd_display_string("Payment Success", 1)
        time.sleep(1)
    else:
        show_payment_failed()

    return payment_valid


# ---------------- Dispense ----------------
def dispense_drink(drink_name):
    lcd.lcd_clear()
    lcd.lcd_display_string("Dispensing...", 1)
    lcd.lcd_display_string(drink_name, 2)

    servo.set_servo_position(90)
    time.sleep(2)
    servo.set_servo_position(0)


# ---------------- Online Order ----------------
def online_order():
    lcd.lcd_clear()
    lcd.lcd_display_string("Scan QR to", 1)
    lcd.lcd_display_string("collect order", 2)
    time.sleep(1)

    qr_result = scan_qr(timeout=30)

    if qr_result is None:
        lcd.lcd_clear()
        lcd.lcd_display_string("No QR detected", 1)
        lcd.lcd_display_string("Try again", 2)
        time.sleep(2)
        return

    if "|" not in qr_result:
        lcd.lcd_clear()
        lcd.lcd_display_string("Invalid QR code", 1)
        time.sleep(2)
        return

    order_id, drink_name = qr_result.split("|", 1)

    if drink_name not in DRINKS:
        lcd.lcd_clear()
        lcd.lcd_display_string("Unknown drink", 1)
        lcd.lcd_display_string(drink_name, 2)
        time.sleep(2)
        return

    lcd.lcd_clear()
    lcd.lcd_display_string("Order:", 1)
    lcd.lcd_display_string(order_id, 2)
    time.sleep(2)

    dispense_drink(drink_name)


# ---------------- Staff / Access Control ----------------
VALID_CODES = {
    "1234": "Technician",
    "5678": "Supplier"
}

RECOVERY_KEY = "6767"
system_locked = False


def get_user_code():
    entered_code = ""
    lcd.lcd_clear()
    lcd.lcd_display_string("Enter Code:", 1)
    lcd.lcd_display_string("Back: '*'", 2)
    time.sleep(1)
    lcd.lcd_clear()
    lcd.lcd_display_string("Enter Code:", 1)

    while len(entered_code) < 4:
        key = get_key_blocking()

        if key == '*':
            return None

        if key is not None and str(key).isdigit():
            entered_code += str(key)
            lcd.lcd_display_string("*" * len(entered_code), 2)

    return entered_code


def get_recovery_key():
    entered_code = ""
    lcd.lcd_clear()
    lcd.lcd_display_string("Recovery Key:", 1)

    while len(entered_code) < 4:
        key = get_key_blocking()
        if key is not None and str(key).isdigit():
            entered_code += str(key)
            lcd.lcd_display_string("*" * len(entered_code), 2)

    return entered_code


def verify_code(code):
    if code in VALID_CODES:
        return True, VALID_CODES[code]
    return False, None


def unlock_door(user_type):
    lcd.lcd_clear()
    lcd.lcd_display_string("Access Granted", 1)
    lcd.lcd_display_string(user_type, 2)

    servo.set_servo_position(90)
    time.sleep(5)
    servo.set_servo_position(0)

    lcd.lcd_clear()
    lcd.lcd_display_string("Door Locked", 1)
    time.sleep(2)


def deny_access():
    lcd.lcd_clear()
    lcd.lcd_display_string("Invalid Code", 1)
    lcd.lcd_display_string("Access Denied", 2)

    buzzer.beep(0.3, 0.3, 3)
    time.sleep(2)


def authenticate():
    global system_locked

    if system_locked:
        lcd.lcd_clear()
        lcd.lcd_display_string("System Locked", 1)
        lcd.lcd_display_string("Enter Recovery", 2)
        time.sleep(2)

        recovery = get_recovery_key()

        if recovery == RECOVERY_KEY:
            system_locked = False
            lcd.lcd_clear()
            lcd.lcd_display_string("Unlocked!", 1)
            time.sleep(2)
        else:
            lcd.lcd_clear()
            lcd.lcd_display_string("Wrong Recovery", 1)
            time.sleep(2)
            buzzer.beep(0.3, 0.3, 3)
            return False

    attempts = 0
    MAX_ATTEMPTS = 3

    while attempts < MAX_ATTEMPTS:
        code = get_user_code()

        if code is None:
            lcd.lcd_clear()
            return False

        lcd.lcd_clear()
        lcd.lcd_display_string("Verifying...", 1)
        time.sleep(1)

        valid, user_type = verify_code(code)

        if valid:
            unlock_door(user_type)
            return True
        else:
            attempts += 1
            deny_access()

    system_locked = True
    lcd.lcd_clear()
    lcd.lcd_display_string("System Locked", 1)
    lcd.lcd_display_string("Too Many Tries", 2)
    buzzer.beep(0.2, 0.2, 5)
    return False


# ---------------- Slide Switch Monitor ----------------
def monitor_switch():
    global machine_locked
    last_state = switch.read_slide_switch()

    while True:
        current_state = switch.read_slide_switch()

        if current_state != last_state:
            buzzer.beep(0.3, 0.3, 3)

            machine_locked = True
            lcd.lcd_clear()
            lcd.lcd_display_string("Machine Locked", 1)
            time.sleep(5)
            machine_locked = False

            print("Switch flipped — machine temporarily locked")

        last_state = current_state
        time.sleep(0.1)


# ---------------- Moisture Sensor Monitor ----------------
def monitor_moisture():
    global moisture_detected

    while True:
        value = moisture_sensor.read_sensor()

        if value and not moisture_detected:
            moisture_detected = True
            buzzer.beep(0.3, 0.3, 3)
            print("Moisture detected!")
        elif not value:
            moisture_detected = False

        time.sleep(1)


# ---------------- Main Menu ----------------
def main():
    keypad.init(key_pressed)
    keypad_thread = Thread(target=keypad.get_key, daemon=True)
    keypad_thread.start()

    switch.init()
    switch_thread = Thread(target=monitor_switch, daemon=True)
    switch_thread.start()

    moisture_sensor.init()
    moisture_thread = Thread(target=monitor_moisture, daemon=True)
    moisture_thread.start()

    if not init_camera():
        lcd.lcd_clear()
        lcd.lcd_display_string("Camera Error", 1)
        time.sleep(2)

    try:
        while True:
            lcd.lcd_clear()
            lcd.lcd_display_string("1.Order Drink", 1)
            lcd.lcd_display_string("2.Online Order", 2)

            keyvalue = get_key_blocking()

            if keyvalue == 1:
                drink_name = display_menu()
                if confirm_selection():
                    if process_payment():
                        dispense_drink(drink_name)

            elif keyvalue == 2:
                online_order()

            elif keyvalue == '#':
                authenticate()

            time.sleep(1)
    finally:
        close_camera()


if __name__ == "__main__":
    main()