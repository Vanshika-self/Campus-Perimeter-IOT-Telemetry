-- Raw telemetry from field nodes
CREATE TABLE IF NOT EXISTS telemetry (
    id              BIGSERIAL PRIMARY KEY,
    zone_id         TEXT        NOT NULL,
    motion_detected BOOLEAN     NOT NULL,
    battery_pct     INT         NOT NULL CHECK (battery_pct BETWEEN 0 AND 100),
    signal_dbm      INT         NOT NULL,
    ts              TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_telemetry_zone_ts ON telemetry (zone_id, ts);

-- Alert rules live in SQL: change thresholds here, no Python change needed
CREATE OR REPLACE VIEW v_alerts AS
SELECT id, zone_id, ts, 'LOW_BATTERY' AS alert_type, 'HIGH' AS severity,
       'Battery at ' || battery_pct || '%' AS detail
FROM telemetry WHERE battery_pct < 20
UNION ALL
SELECT id, zone_id, ts, 'NIGHT_MOTION', 'CRITICAL',
       'Motion detected between 22:00 and 05:00 (IST)'
FROM telemetry
WHERE motion_detected
  AND (EXTRACT(HOUR FROM ts AT TIME ZONE 'Asia/Kolkata') >= 22
       OR EXTRACT(HOUR FROM ts AT TIME ZONE 'Asia/Kolkata') < 5)
UNION ALL
SELECT id, zone_id, ts, 'WEAK_SIGNAL', 'MEDIUM',
       'Signal at ' || signal_dbm || ' dBm'
FROM telemetry WHERE signal_dbm < -100;
