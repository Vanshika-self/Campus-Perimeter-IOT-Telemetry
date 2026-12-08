"""Daily incident report: SQL summary -> structured prompt -> LLM -> Markdown file."""
import argparse
import json
import os
from datetime import datetime, timedelta, timezone

import psycopg2
import requests
from dotenv import load_dotenv
from psycopg2.extras import RealDictCursor

load_dotenv()
DB_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/iot_telemetry")
GROQ_KEY = os.getenv("GROQ_API_KEY")
MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
IST = timezone(timedelta(hours=5, minutes=30))

NODE_SUMMARY_SQL = """
SELECT zone_id,
       COUNT(*)                                   AS readings,
       COUNT(*) FILTER (WHERE motion_detected)    AS motion_events,
       MIN(battery_pct)                           AS min_battery,
       ROUND(AVG(signal_dbm))                     AS avg_signal_dbm,
       MIN(signal_dbm)                            AS worst_signal_dbm,
       MAX(ts AT TIME ZONE 'Asia/Kolkata')::text  AS last_seen_ist
FROM telemetry
WHERE (ts AT TIME ZONE 'Asia/Kolkata')::date = %s
GROUP BY zone_id ORDER BY zone_id;
"""

ALERT_SUMMARY_SQL = """
SELECT zone_id, alert_type, severity, COUNT(*) AS occurrences,
       MIN(ts AT TIME ZONE 'Asia/Kolkata')::text AS first_seen_ist,
       MAX(ts AT TIME ZONE 'Asia/Kolkata')::text AS last_seen_ist
FROM v_alerts
WHERE (ts AT TIME ZONE 'Asia/Kolkata')::date = %s
GROUP BY zone_id, alert_type, severity
ORDER BY CASE severity WHEN 'CRITICAL' THEN 1 WHEN 'HIGH' THEN 2 ELSE 3 END, occurrences DESC;
"""

SYSTEM_PROMPT = """You are a field-operations analyst for a perimeter surveillance IoT network.
You write concise, factual technical incident reports for a security supervisor.
Rules:
- Use ONLY the data provided. Never invent zones, numbers or times.
- If a section has no data, write "No incidents recorded."
- Severity order: CRITICAL > HIGH > MEDIUM.
- Output valid Markdown using exactly the sections requested."""


def fetch(sql, date):
    conn = psycopg2.connect(DB_URL)
    with conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(sql, (date,))
        return [dict(r) for r in cur.fetchall()]


def build_prompt(date, nodes, alerts):
    return f"""Generate the daily incident report for {date}.

## NODE HEALTH DATA (JSON)
{json.dumps(nodes, indent=2, default=str)}

## ALERT DATA (JSON)
{json.dumps(alerts, indent=2, default=str)}

## REQUIRED SECTIONS
1. **Executive Summary** - 3 sentences max, overall network status.
2. **Critical Incidents** - night-time motion events: zone, count, time window.
3. **Node Health** - table with columns: Zone | Min Battery | Avg Signal | Status.
4. **Recommended Actions** - 3-5 numbered, specific actions (e.g. replace battery in X).
5. **Risk Level** - one of LOW / MEDIUM / HIGH with a one-line justification.
6. **Data Quality Notes** - mention any node whose worst_signal_dbm is below -100 or whose battery is falling fast, as possible hardware faults. If none, write 'No issues.'"""


def call_llm(prompt):
    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_KEY}"},
        json={
            "model": MODEL,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        },
        timeout=60,
    )
    if r.status_code != 200:
        print(f"Groq error {r.status_code} (model={MODEL}):", r.text)
        raise SystemExit(1)
    return r.json()["choices"][0]["message"]["content"]


def fallback_report(date, nodes, alerts):
    """Used when no API key is set, so the pipeline still works offline."""
    lines = [f"# Daily Incident Report - {date} (template mode)", "", "## Alerts"]
    lines += [f"- [{a['severity']}] {a['zone_id']}: {a['alert_type']} x{a['occurrences']}" for a in alerts] or ["No incidents recorded."]
    lines += ["", "## Node Health", "| Zone | Min Battery | Avg Signal |", "|---|---|---|"]
    lines += [f"| {n['zone_id']} | {n['min_battery']}% | {n['avg_signal_dbm']} dBm |" for n in nodes]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--date", default=datetime.now(IST).date().isoformat())
    args = p.parse_args()

    nodes = fetch(NODE_SUMMARY_SQL, args.date)
    alerts = fetch(ALERT_SUMMARY_SQL, args.date)
    if not nodes:
        print("No telemetry for this date. Run the simulator first.")
        return

    prompt = build_prompt(args.date, nodes, alerts)
    report = call_llm(prompt) if GROQ_KEY else fallback_report(args.date, nodes, alerts)

    os.makedirs("reports", exist_ok=True)
    path = f"reports/report_{args.date}.md"
    with open(path, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"Report saved: {path}")


if __name__ == "__main__":
    main()
