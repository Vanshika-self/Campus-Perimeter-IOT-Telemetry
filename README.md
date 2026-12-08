# Campus Perimeter IoT Telemetry & Automated Incident Reporter

Simulated field nodes send sensor data to a FastAPI server, PostgreSQL flags anomalies with SQL rules, and an LLM turns the day's logs into a technical incident report.

## Overview
Four virtual field nodes (ESP32-style) send motion, battery and signal-strength readings every 5 seconds to a FastAPI server, which stores them in PostgreSQL. A SQL view flags anomalies such as night-time motion, low battery and weak signal. At the end of the day, SQL summaries are passed to an LLM through a structured prompt to generate a Markdown incident report.

## Architecture
```
Simulator (4 nodes, every 5s) -> FastAPI /telemetry -> PostgreSQL
-> SQL view v_alerts -> generate_report.py -> Groq LLM -> reports/report_DATE.md
```

## Tech Stack
Python, FastAPI, PostgreSQL, Docker, Groq API, Wokwi (ESP32 + PIR)

## Simulated Zones
`ZONE-A-MAIN-GATE`, `ZONE-B-LIBRARY`, `ZONE-C-HOSTEL-FENCE`, `ZONE-D-PARKING`

## Alert Rules (`sql/schema.sql`)
| Rule | Condition | Severity |
|---|---|---|
| LOW_BATTERY | battery < 20% | HIGH |
| NIGHT_MOTION | motion between 22:00 and 05:00 IST | CRITICAL |
| WEAK_SIGNAL | signal < -100 dBm | MEDIUM |

## Demo

**Virtual ESP32 + PIR node (Wokwi)**

![Wokwi circuit](screenshots/06_wokwi_circuit.png)
![Motion detected](screenshots/07_wokwi_motion_detected.png)

Wokwi project: <https://wokwi.com/projects/482830055831080961>

**Simulator sending data from 4 zones**

![Simulator](screenshots/01_simulator_running.png)

**API documentation**

![API docs](screenshots/02_fastapi_docs.png)

**Alerts flagged by SQL**

![Alerts](screenshots/03_alerts.png)

**SQL queries: zone with most motion, alerts per zone**

![SQL](screenshots/04_sql_query.png)

**Generated incident report** (full sample: [reports/sample_report.md](reports/sample_report.md))

![Report](screenshots/05_incident_report.png)

## How to Run (Windows)
Requirements: Python 3.10+, Docker Desktop, a free Groq API key.

```bash
docker compose up -d
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```
Open `.env` and set `GROQ_API_KEY` and `GROQ_MODEL=openai/gpt-oss-120b`. Then, in three terminals (activate `venv` in each):

```bash
uvicorn app.main:app --reload                       # terminal 1: API
python simulator/simulator.py --night --interval 1  # terminal 2: data (--night stamps data at 2 AM)
python report/generate_report.py                    # terminal 3: report
```
API docs: http://localhost:8000/docs | Alerts: `/alerts` | Node status: `/nodes`

## Project Structure
```
app/main.py                FastAPI server
simulator/simulator.py     4 virtual field nodes
sql/schema.sql             table and alert rules (v_alerts view)
sql/useful_queries.sql     analysis queries
report/generate_report.py  SQL summary -> prompt -> LLM -> Markdown
wokwi/                     ESP32 + PIR sketch and circuit
reports/                   generated reports
screenshots/               demo images
```

## Prompt Design
- The system prompt restricts the model to the provided data only and fixes the severity order.
- SQL results are passed to the model as JSON, and the prompt demands six fixed report sections.
- Temperature is 0.2 for consistent output.
- A "Data Quality Notes" section is built from signal and battery data, because the pipeline has no weather data and the model would have invented it.

## What I Learned
- My LLM call failed with a 404. I added error logging, found the model had been retired, and listed the live models from Groq's `/models` endpoint to pick a replacement.
- Keeping alert rules in a SQL view means thresholds can change without touching Python code. Timezone handling (`AT TIME ZONE 'Asia/Kolkata'`) matters for night-time rules.
- Passing real data as JSON and restricting the model to it reduces hallucination in generated reports.