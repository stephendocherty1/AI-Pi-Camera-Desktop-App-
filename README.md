# pi-vision

**Edge AI object detection on a Raspberry Pi, with event logging and a live web dashboard.**

pi-vision runs a neural network directly on the [Raspberry Pi AI Camera](https://www.raspberrypi.com/products/ai-camera/) (Sony IMX500 sensor). It watches for the objects you choose, such as people, cars, birds and pets, and turns millions of frames a day into a handful of useful events. Each event has a timestamp, confidence score and annotated snapshot, all browsable from any device on your home network.

![Dashboard](docs/dashboard.png)
*Dashboard shown with sample data.*

## Why it's interesting

- **The AI runs on the sensor, not the Pi.** The IMX500 has its own inference processor, so the Pi's CPU stays almost idle. The camera sends back results, not just pixels.
- **Signal, not noise.** At about 30 frames a second, logging every detection would create millions of rows. An event filter keeps the single most confident detection per object type, and only once per cooldown window (30 seconds by default).
- **Private by design.** Everything stays on the Pi. No cloud and no subscription. Old events and snapshots are deleted automatically after 14 days.
- **Production habits on a hobby budget.** Config file rather than hard-coded values, unit tests, automatic data retention, and system services that restart on failure.

## How it works

```mermaid
flowchart LR
    A[IMX500 sensor<br/>runs MobileNet SSD] -->|frame + detections| B[detector.py<br/>parse and convert boxes]
    B --> C[EventFilter<br/>targets and cooldown]
    C -->|new event| D[(SQLite<br/>detections.db)]
    C -->|new event| E[Annotated JPEG<br/>data/snapshots]
    D --> F[dashboard.py<br/>Flask]
    E --> F
    F --> G[Browser on phone or laptop]
```

| File | What it does |
|---|---|
| `pi_vision/detector.py` | Loads the model onto the camera, reads detections from each frame, saves snapshots and logs events |
| `pi_vision/events.py` | Turns a stream of per-frame detections into meaningful events (no camera needed, fully unit tested) |
| `pi_vision/db.py` | SQLite storage: insert, counts, hourly activity and retention cleanup |
| `pi_vision/dashboard.py` | Web dashboard and a JSON API at `/api/summary` |
| `config.toml` | Every setting in one place |

## Hardware

- Raspberry Pi 4 or 5 (any Pi with a camera connector works; a Pi 5 is quickest)
- Raspberry Pi AI Camera
- Raspberry Pi OS Bookworm or later

## Setup

```bash
git clone https://github.com/<your-username>/pi-vision.git
cd pi-vision
./scripts/install.sh      # camera firmware, models, Python environment, labels
sudo reboot               # first time only
```

Run it:

```bash
.venv/bin/python -m pi_vision.detector     # terminal 1
.venv/bin/python -m pi_vision.dashboard    # terminal 2
```

Open `http://<your-pi-hostname>.local:8000` on your phone or laptop.

To start both automatically at boot:

```bash
./scripts/install_services.sh
```

## Configuration

Edit `config.toml`:

| Setting | Default | Meaning |
|---|---|---|
| `camera.threshold` | `0.55` | Minimum confidence to count a detection |
| `events.targets` | person, cat, dog, bird, car | Labels to log (empty list = everything) |
| `events.cooldown_seconds` | `30` | Log the same label at most once per window |
| `storage.retention_days` | `14` | Auto-delete older events and snapshots |
| `dashboard.port` | `8000` | Web dashboard port |

Any of the 80 COCO object classes can be added to `targets`.

## Tests

The event logic, database and dashboard are tested without needing a camera:

```bash
.venv/bin/python -m pytest
```

## Roadmap

- [ ] Daily summary using an LLM ("12 birds today, busiest at 8am, a fox at 2:14am")
- [ ] Push notifications for chosen labels
- [ ] Swap in a custom-trained model (for example, garden bird species)
- [ ] Combine with Pimoroni Enviro+ readings on the same dashboard

## Licence

MIT. See [LICENSE](LICENSE).
