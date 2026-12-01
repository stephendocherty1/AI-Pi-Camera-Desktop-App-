"""Load settings from config.toml, falling back to sensible defaults."""

from __future__ import annotations

import tomllib
from copy import deepcopy
from pathlib import Path

DEFAULTS: dict = {
    "camera": {
        "model": "/usr/share/imx500-models/imx500_network_ssd_mobilenetv2_fpnlite_320x320_pp.rpk",
        "labels": "assets/coco_labels.txt",
        "threshold": 0.55,
        "resolution": [1280, 720],
    },
    "events": {
        "targets": ["person", "cat", "dog", "bird", "car"],
        "cooldown_seconds": 30,
    },
    "storage": {
        "database": "data/detections.db",
        "snapshots": "data/snapshots",
        "retention_days": 14,
    },
    "dashboard": {
        "host": "0.0.0.0",
        "port": 8000,
    },
}


def load(path: str | Path = "config.toml") -> dict:
    """Merge config.toml (if present) over the defaults, one section at a time."""
    cfg = deepcopy(DEFAULTS)
    path = Path(path)
    if path.exists():
        with path.open("rb") as f:
            user = tomllib.load(f)
        for section, values in user.items():
            cfg.setdefault(section, {}).update(values)
    return cfg
