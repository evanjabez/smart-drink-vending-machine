# Smart Drink Vending Machine

A Raspberry Pi vending machine with keypad ordering, RFID and QR payment, online pre-orders through a web app, PIN-protected staff access and tamper/leak alerts. Built as a DevOps team project with Agile sprints, automated testing, CI and Docker/Kubernetes deployment.

![CI](../../actions/workflows/ci.yml/badge.svg)

**33 automated tests** cover the machine logic and the web app, running on every push through GitHub Actions. Fake hardware means no Pi is needed to test.

## Features

| Area | What it does |
|---|---|
| **Ordering** | Browse 10 drinks on the LCD with the keypad (`#` next, `*` back, `0` select), then confirm the choice |
| **Payment** | Tap an RFID card (10 s timeout) or scan a QR code with the Pi camera (30 s timeout). Shows *Payment Failed* on timeout or an invalid card. |
| **Dispensing** | A servo releases the drink once payment succeeds |
| **Online orders** | Order and pay on the web app, which issues an `order_id\|drink` collection QR. Scanning it at the machine dispenses the drink. |
| **Staff access** | A 4-digit PIN for Technician and Supplier roles unlocks the door servo. 3 wrong codes lock the system until the recovery key is entered. |
| **Tamper alert** | Flipping the slide switch sounds the buzzer and locks the keypad for 5 s |
| **Leak alert** | The moisture sensor triggers the buzzer when liquid is detected |

## Architecture

```mermaid
flowchart LR
    subgraph Pi["Raspberry Pi"]
        M[vending_machine.py<br/>main loop]
        K[Keypad thread] -->|queue| M
        S[Slide switch thread] -->|lock flag| M
        W[Moisture thread] --> B
        M --> LCD[LCD]
        M --> SV[Servo]
        M --> B[Buzzer]
        M --> R[RFID reader]
        M --> C[Pi camera + pyzbar]
    end
    subgraph K8s["Kubernetes"]
        F[Flask web app<br/>2 replicas]
    end
    U[Customer phone] -->|order + pay| F
    F -->|collection QR| U
    U -->|shows QR| C
    D[(drinks.py)] -.shared menu.- M
    D -.shared menu.- F
```

- **One menu for both apps:** `drinks.py` holds the drinks and prices, so the machine and the website can't drift apart.
- **Concurrency:** the keypad, slide switch and moisture sensor each run in their own daemon thread. Keypresses pass to the main loop through a thread-safe `queue.Queue`.
- **Hardware abstraction:** all device access goes through `hal_*` modules. The tests swap in fake LCD, keypad, RFID, servo and buzzer objects, plus a fake clock, so timeouts are tested instantly.

## Hardware

Raspberry Pi · keypad · LCD · RFID reader · Pi Camera (Picamera2) · servo motor · buzzer · slide switch · moisture sensor

## Testing

```bash
pip install -r requirements-dev.txt
pytest -v
```

| Suite | Tests | Covers |
|---|---|---|
| `tests/test_machine.py` | 26 | Menu navigation, selection, both payment routes, RFID accept/reject/timeout, dispensing, PIN checks, 3-attempt lockout and recovery, online-order QR handling |
| `tests/test_web.py` | 7 | Menu, payment and collection pages, price consistency, and rejecting unknown drinks |

The automated tests are traced to the [test plan](docs/test_cases.csv), which has 30 cases, and to the requirements in the [SRS](docs/SRS.md). Six hardware-dependent cases (the physical LCD, RFID tap, camera, servo, buzzer and the QR timeout) are run by hand on the Pi. `tests/manual/test_moisture_manual.py` is the manual sensor check.

## Deployment

The web app ships as a Docker image (gunicorn) and runs on Kubernetes with readiness and liveness probes:

```bash
docker build -t vending-web .
kubectl apply -f k8s/deployment.yaml     # Service on NodePort 30500
```

The CI pipeline (`.github/workflows/ci.yml`) runs the tests, then builds the image.

The machine runs directly on the Pi, because it needs GPIO and the camera. It also needs the course `hal` package (the hardware drivers) on the Python path:

```bash
pip install picamera2 pyzbar
cd src && python3 vending_machine.py
```

## Development process

The project was run in Agile sprints:

| Sprint | Dates (2026) | Goal |
|---|---|---|
| 4 | 21 Jul – 29 Jul | Main menu and payment processing |
| 5 | 29 Jul – 12 Aug | Authentication services and web application |
| 6 | 12 Aug – 18 Aug | Docker and Kubernetes deployment |

## Repository layout

```
src/
  vending_machine.py     machine application (Pi)
  app.py                 Flask web app: menu, payment, collection QR
  drinks.py              shared drink list and prices
  templates/             menu, payment and collection pages
tests/
  conftest.py            fake hardware and fake clock
  test_machine.py        machine logic tests
  test_web.py            web app tests
  manual/                hardware checks run on the Pi
k8s/deployment.yaml      Kubernetes Deployment and Service
Dockerfile
.github/workflows/ci.yml
docs/
  SRS.md                 System/Software Requirements Specification
  test_cases.csv         test plan and results
```

> **Note:** the PINs, recovery key and card ID in the code are demo values for the prototype. A production machine would load them from secure configuration, not source code. Online payment is simulated: the payment QR shows the amount, and *Payment Done* moves on to collection.

## Team

ET0735 DevOps for AIoT group project (DCPE 2A04 Group C), Singapore Polytechnic, 2026.
