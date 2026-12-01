import time

from pi_vision import config, db
from pi_vision.dashboard import create_app


def make_cfg(tmp_path):
    cfg = config.load(tmp_path / "missing.toml")
    cfg["storage"]["database"] = str(tmp_path / "test.db")
    cfg["storage"]["snapshots"] = str(tmp_path / "snaps")
    return cfg


def test_insert_and_count(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    now = time.time()
    db.insert_detection(conn, "cat", 0.8, (1, 2, 3, 4), "a.jpg", now)
    db.insert_detection(conn, "cat", 0.9, None, None, now)
    db.insert_detection(conn, "person", 0.7, None, None, now - 3 * 86400)
    counts = db.counts_since(conn, now - 86400)
    assert counts == [{"label": "cat", "n": 2, "best": 0.9}]
    assert len(db.recent(conn)) == 3


def test_retention_cleanup(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    now = time.time()
    db.insert_detection(conn, "cat", 0.8, None, "old.jpg", now - 30 * 86400)
    db.insert_detection(conn, "cat", 0.8, None, "new.jpg", now)
    assert db.delete_older_than(conn, now - 86400) == ["old.jpg"]
    assert [r["snapshot"] for r in db.recent(conn)] == ["new.jpg"]


def test_dashboard_renders(tmp_path):
    cfg = make_cfg(tmp_path)
    conn = db.connect(cfg["storage"]["database"])
    db.insert_detection(conn, "bird", 0.77, (0, 0, 5, 5), "x.jpg")
    client = create_app(cfg).test_client()
    page = client.get("/")
    assert page.status_code == 200 and b"bird" in page.data
    assert client.get("/api/summary").get_json()["total_24h"] == 1


def test_dashboard_empty_state(tmp_path):
    client = create_app(make_cfg(tmp_path)).test_client()
    assert b"Nothing detected yet" in client.get("/").data
