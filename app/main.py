import os
from datetime import datetime
from typing import Optional

import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import BaseModel, Field

load_dotenv()
DB_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/iot_telemetry")

app = FastAPI(title="IoT Field Telemetry API")


class Reading(BaseModel):
    zone_id: str
    motion_detected: bool
    battery_pct: int = Field(ge=0, le=100)
    signal_dbm: int
    ts: Optional[datetime] = None  # optional: lets the simulator replay night-time data


def run(sql, params=None, fetch=False):
    conn = psycopg2.connect(DB_URL)
    try:
        with conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            return cur.fetchall() if fetch else None
    finally:
        conn.close()


@app.post("/telemetry")
def ingest(r: Reading):
    run(
        "INSERT INTO telemetry (zone_id, motion_detected, battery_pct, signal_dbm, ts) "
        "VALUES (%s, %s, %s, %s, COALESCE(%s, now()))",
        (r.zone_id, r.motion_detected, r.battery_pct, r.signal_dbm, r.ts),
    )
    return {"status": "stored"}


@app.get("/alerts")
def alerts(limit: int = 50):
    return run("SELECT * FROM v_alerts ORDER BY ts DESC LIMIT %s", (limit,), fetch=True)


@app.get("/nodes")
def nodes():
    """Latest status of every node + whether it looks offline."""
    return run(
        """
        SELECT DISTINCT ON (zone_id) zone_id, battery_pct, signal_dbm, motion_detected, ts,
               (ts < now() - INTERVAL '60 seconds') AS looks_offline
        FROM telemetry ORDER BY zone_id, ts DESC
        """,
        fetch=True,
    )
