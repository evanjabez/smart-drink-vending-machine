# test_moisture_manual.py
# Manual hardware check for the moisture sensor and buzzer (run on the Raspberry Pi).
import time
from hal import hal_moisture_sensor as moisture_sensor
from hal import hal_buzzer as buzzer


def main():
    moisture_sensor.init()
    buzzer.init()
    print("Reading moisture sensor. Press Ctrl+C to stop.")
    print("Try touching the sensor probes with a wet finger/water to see the value change.")

    try:
        while True:
            value = moisture_sensor.read_sensor()
            print("Moisture reading:", value)

            if value:
                buzzer.beep(0.3, 0.3, 3)

            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
