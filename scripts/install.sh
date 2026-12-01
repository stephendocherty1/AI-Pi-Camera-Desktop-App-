#!/usr/bin/env bash
# One-off setup on Raspberry Pi OS (Bookworm or later).
set -euo pipefail
cd "$(dirname "$0")/.."

echo "==> Installing camera firmware, models and Python libraries"
sudo apt update
sudo apt install -y imx500-all python3-picamera2 python3-pil python3-numpy

echo "==> Creating virtual environment (sharing the system picamera2)"
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt

echo "==> Downloading COCO labels"
mkdir -p assets data/snapshots
curl -fsSL -o assets/coco_labels.txt \
  https://raw.githubusercontent.com/raspberrypi/picamera2/main/examples/imx500/assets/coco_labels.txt

echo
echo "Done. If this is the first time using the AI Camera, reboot now: sudo reboot"
echo "Then run:  .venv/bin/python -m pi_vision.detector"
echo "And:       .venv/bin/python -m pi_vision.dashboard"
