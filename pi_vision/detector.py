"""Run object detection on the Raspberry Pi AI Camera and log events.

The neural network runs on the IMX500 sensor itself, so the Pi's CPU only has
to read the results, decide whether something is worth logging, and save a
snapshot. Run with:

    python -m pi_vision.detector --config config.toml
"""

from __future__ import annotations

import argparse
import logging
import signal
import time
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw

from . import config as config_mod
from . import db
from .events import Detection, EventFilter

log = logging.getLogger("pi_vision.detector")

CLEANUP_INTERVAL_SECONDS = 3600


def load_labels(intrinsics, labels_path: str) -> list[str]:
    """Use labels bundled with the model, else the labels file, else none."""
    labels = list(intrinsics.labels) if intrinsics.labels else []
    if not labels and labels_path and Path(labels_path).exists():
        labels = Path(labels_path).read_text().splitlines()
    if not labels:
        log.warning("No labels found - events will be logged as class_<n>. Run scripts/install.sh.")
    if getattr(intrinsics, "ignore_dash_labels", False):
        labels = [label for label in labels if label and label != "-"]
    return labels


def parse_detections(imx500, picam2, intrinsics, metadata, labels, threshold) -> list[Detection]:
    """Read the network output tensors from frame metadata and convert to pixel boxes."""
    outputs = imx500.get_outputs(metadata, add_batch=True)
    if outputs is None:
        return []

    _, input_h = imx500.get_input_size()
    boxes, scores, classes = outputs[0][0], outputs[1][0], outputs[2][0]
    if intrinsics.bbox_normalization:
        boxes = boxes / input_h
    if intrinsics.bbox_order == "xy":
        boxes = boxes[:, [1, 0, 3, 2]]

    results = []
    for box, score, cls in zip(boxes, scores, classes):
        if score < threshold:
            continue
        x, y, w, h = imx500.convert_inference_coords(tuple(box), metadata, picam2)
        idx = int(cls)
        label = labels[idx] if 0 <= idx < len(labels) else f"class_{idx}"
        results.append(Detection(label, float(score), (int(x), int(y), int(w), int(h))))
    return results


def save_snapshot(frame, detections: list[Detection], folder: Path, ts: float) -> str:
    """Save an annotated JPEG of the frame and return its filename."""
    folder.mkdir(parents=True, exist_ok=True)
    # XBGR8888 frames come through as [R, G, B, 255] per pixel
    image = Image.fromarray(frame[:, :, :3])
    draw = ImageDraw.Draw(image)
    for d in detections:
        x, y, w, h = d.box
        draw.rectangle([x, y, x + w, y + h], outline=(255, 64, 64), width=3)
        draw.text((x + 6, max(y - 16, 2)), f"{d.label} {d.confidence:.0%}", fill=(255, 64, 64))
    name = datetime.fromtimestamp(ts).strftime("%Y%m%d-%H%M%S") + f"-{detections[0].label}.jpg"
    image.save(folder / name, quality=85)
    return name


def cleanup(conn, snapshot_dir: Path, retention_days: float) -> None:
    """Delete events and snapshots older than the retention period."""
    cutoff = time.time() - retention_days * 86400
    removed = db.delete_older_than(conn, cutoff)
    for name in removed:
        (snapshot_dir / name).unlink(missing_ok=True)
    if removed:
        log.info("Cleanup removed %d old snapshots", len(removed))


def run(cfg: dict) -> None:
    # Imported here so the rest of the package (and the tests) work without a camera
    from picamera2 import Picamera2
    from picamera2.devices import IMX500
    from picamera2.devices.imx500 import NetworkIntrinsics

    cam_cfg, ev_cfg, st_cfg = cfg["camera"], cfg["events"], cfg["storage"]

    imx500 = IMX500(cam_cfg["model"])
    intrinsics = imx500.network_intrinsics or NetworkIntrinsics()
    if not intrinsics.task:
        intrinsics.task = "object detection"
    labels = load_labels(intrinsics, cam_cfg.get("labels", ""))
    intrinsics.update_with_defaults()

    picam2 = Picamera2(imx500.camera_num)
    video_config = picam2.create_preview_configuration(
        main={"format": "XBGR8888", "size": tuple(cam_cfg["resolution"])},
        controls={"FrameRate": intrinsics.inference_rate},
        buffer_count=12,
    )
    log.info("Loading model onto the camera (first run can take a minute)...")
    imx500.show_network_fw_progress_bar()
    picam2.start(video_config, show_preview=False)
    if intrinsics.preserve_aspect_ratio:
        imx500.set_auto_aspect_ratio()

    conn = db.connect(st_cfg["database"])
    snapshot_dir = Path(st_cfg["snapshots"])
    events = EventFilter(set(ev_cfg["targets"]), float(ev_cfg["cooldown_seconds"]))
    threshold = float(cam_cfg["threshold"])

    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    log.info("Watching for: %s", ", ".join(sorted(events.targets)) or "everything")
    last_cleanup = 0.0
    try:
        while not stopping:
            request = picam2.capture_request()
            try:
                metadata = request.get_metadata()
                detections = parse_detections(imx500, picam2, intrinsics, metadata, labels, threshold)
                now = time.time()
                fresh = events.select(detections, now)
                if fresh:
                    frame = request.make_array("main")
                    snap = save_snapshot(frame, fresh, snapshot_dir, now)
                    for d in fresh:
                        db.insert_detection(conn, d.label, d.confidence, d.box, snap, now)
                    log.info("Event: %s (%s)", ", ".join(f"{d.label} {d.confidence:.0%}" for d in fresh), snap)
            finally:
                request.release()

            if time.time() - last_cleanup > CLEANUP_INTERVAL_SECONDS:
                cleanup(conn, snapshot_dir, float(st_cfg["retention_days"]))
                last_cleanup = time.time()
    finally:
        picam2.stop()
        conn.close()
        log.info("Stopped cleanly")


def main() -> None:
    parser = argparse.ArgumentParser(description="Log object detections from the Pi AI Camera")
    parser.add_argument("--config", default="config.toml", help="path to config.toml")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    run(config_mod.load(args.config))


if __name__ == "__main__":
    main()
