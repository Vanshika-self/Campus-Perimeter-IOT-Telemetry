"""Simulates 4 field nodes (ESP32/LoRa style) sending a reading every N seconds."""
import argparse
import random
import time
from datetime import datetime, timedelta, timezone

import requests

API = "http://localhost:8000/telemetry"
IST = timezone(timedelta(hours=5, minutes=30))


class Node:
    def __init__(self, zone_id, battery, base_signal, drain, faulty=False):
        self.zone_id = zone_id
        self.battery = battery
        self.base_signal = base_signal
        self.drain = drain          # % lost per reading (fast so demo shows low battery)
        self.faulty = faulty        # faulty node has a weak, noisy radio

    def read(self, night):
        self.battery = max(0, self.battery - self.drain)
        signal = self.base_signal + random.randint(-6, 6)
        if self.faulty:
            signal -= random.randint(10, 25)
        # more motion at night in this simulation, so alerts show up in the demo
        motion = random.random() < (0.25 if night else 0.08)
        return {
            "zone_id": self.zone_id,
            "motion_detected": motion,
            "battery_pct": int(self.battery),
            "signal_dbm": signal,
        }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--interval", type=float, default=5, help="seconds between readings")
    p.add_argument("--night", action="store_true", help="stamp data as 2 AM IST to demo night alerts")
    args = p.parse_args()

    nodes = [
        Node("ZONE-A-MAIN-GATE", 95, -62, 0.05),
        Node("ZONE-B-LIBRARY", 70, -75, 0.10),
        Node("ZONE-C-HOSTEL-FENCE", 35, -80, 0.20),
        Node("ZONE-D-PARKING", 60, -92, 0.08, faulty=True),
    ]
    print(f"Simulating {len(nodes)} nodes every {args.interval}s. Ctrl+C to stop.")
    while True:
        for n in nodes:
            now = datetime.now(IST)
            night = args.night or now.hour >= 22 or now.hour < 5
            payload = n.read(night)
            if args.night:
                payload["ts"] = now.replace(hour=2, minute=random.randint(0, 59)).isoformat()
            try:
                requests.post(API, json=payload, timeout=3)
                print(payload)
            except requests.RequestException as e:
                print("API not reachable:", e)
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
