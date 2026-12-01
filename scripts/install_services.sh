#!/usr/bin/env bash
# Run the detector and dashboard automatically at boot as user services.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p ~/.config/systemd/user
sed "s#__PROJECT__#$(pwd)#g" systemd/pi-vision-detector.service > ~/.config/systemd/user/pi-vision-detector.service
sed "s#__PROJECT__#$(pwd)#g" systemd/pi-vision-dashboard.service > ~/.config/systemd/user/pi-vision-dashboard.service
systemctl --user daemon-reload
systemctl --user enable --now pi-vision-detector pi-vision-dashboard
sudo loginctl enable-linger "$USER"   # keep services running without being logged in
echo "Services running. Logs: journalctl --user -u pi-vision-detector -f"
