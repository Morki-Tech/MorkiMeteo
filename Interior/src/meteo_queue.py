"""Local queue for sensor readings waiting to be forwarded to Proxmox.

This is NOT the real data store -- it's just a short-lived buffer on
the Pi. Once a reading is confirmed sent, it's deleted here. The real,
permanent data lives in the database on the Proxmox VM.
"""

import sqlite3
import os
import json
import time


def _connect(db_path):
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS pending_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            payload TEXT NOT NULL,
            received_at REAL NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def enqueue(db_path, reading: dict):
    conn = _connect(db_path)
    conn.execute(
        "INSERT INTO pending_readings (payload, received_at) VALUES (?, ?)",
        (json.dumps(reading), time.time()),
    )
    conn.commit()
    conn.close()


def get_pending(db_path, limit=50):
    conn = _connect(db_path)
    rows = conn.execute(
        "SELECT id, payload, received_at FROM pending_readings "
        "ORDER BY id ASC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return [
        {"id": r[0], "reading": json.loads(r[1]), "received_at": r[2]}
        for r in rows
    ]


def count_pending(db_path):
    conn = _connect(db_path)
    n = conn.execute("SELECT COUNT(*) FROM pending_readings").fetchone()[0]
    conn.close()
    return n


def mark_sent(db_path, row_id):
    conn = _connect(db_path)
    conn.execute("DELETE FROM pending_readings WHERE id = ?", (row_id,))
    conn.commit()
    conn.close()
