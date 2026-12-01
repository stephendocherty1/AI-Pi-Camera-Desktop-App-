"""A small web dashboard for browsing detection events.

    python -m pi_vision.dashboard --config config.toml

Then open http://<your-pi>.local:8000 on any device on your home network.
"""

from __future__ import annotations

import argparse
import time
from datetime import datetime
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, send_from_directory

from . import config as config_mod
from . import db


def create_app(cfg: dict) -> Flask:
    app = Flask(__name__)
    conn = db.connect(cfg["storage"]["database"])
    snapshot_dir = Path(cfg["storage"]["snapshots"]).resolve()

    def summary() -> dict:
        since = time.time() - 86400
        counts = db.counts_since(conn, since)
        hourly = db.hourly_counts(conn, since)
        # One card per snapshot (several labels can share a frame), newest first
        latest, seen = [], set()
        for row in db.recent(conn, limit=200):
            if not row["snapshot"] or row["snapshot"] in seen:
                continue
            seen.add(row["snapshot"])
            row["when"] = datetime.fromtimestamp(row["ts"]).strftime("%a %d %b, %H:%M")
            latest.append(row)
            if len(latest) == 12:
                break
        return {
            "total_24h": sum(c["n"] for c in counts),
            "counts_24h": counts,
            "hourly_24h": hourly,
            "recent": latest,
        }

    @app.get("/")
    def index():
        data = summary()
        peak = max((h["n"] for h in data["hourly_24h"]), default=0)
        top = max((c["n"] for c in data["counts_24h"]), default=0)
        return render_template("index.html", **data, peak=peak, top=top,
                               targets=cfg["events"]["targets"])

    @app.get("/api/summary")
    def api_summary():
        return jsonify(summary())

    @app.get("/snapshots/<path:name>")
    def snapshot(name: str):
        if "/" in name or name.startswith("."):
            abort(404)
        return send_from_directory(snapshot_dir, name)

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="pi-vision dashboard")
    parser.add_argument("--config", default="config.toml")
    args = parser.parse_args()
    cfg = config_mod.load(args.config)
    app = create_app(cfg)
    app.run(host=cfg["dashboard"]["host"], port=int(cfg["dashboard"]["port"]))


if __name__ == "__main__":
    main()
