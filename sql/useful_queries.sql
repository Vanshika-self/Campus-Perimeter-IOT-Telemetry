-- Latest alerts
SELECT * FROM v_alerts ORDER BY ts DESC LIMIT 20;

-- Alerts per zone per type today
SELECT zone_id, alert_type, COUNT(*) AS total
FROM v_alerts
WHERE (ts AT TIME ZONE 'Asia/Kolkata')::date = (now() AT TIME ZONE 'Asia/Kolkata')::date
GROUP BY zone_id, alert_type ORDER BY total DESC;

-- Nodes silent for more than 60 seconds (possibly offline)
SELECT zone_id, MAX(ts) AS last_seen
FROM telemetry GROUP BY zone_id
HAVING MAX(ts) < now() - INTERVAL '60 seconds';

-- Battery drain per node (first vs last reading)
SELECT zone_id,
       (ARRAY_AGG(battery_pct ORDER BY ts ASC))[1]  AS first_battery,
       (ARRAY_AGG(battery_pct ORDER BY ts DESC))[1] AS last_battery
FROM telemetry GROUP BY zone_id;

-- Zone with the most motion events today
SELECT zone_id, COUNT(*) AS motion_events
FROM telemetry
WHERE motion_detected
  AND (ts AT TIME ZONE 'Asia/Kolkata')::date = (now() AT TIME ZONE 'Asia/Kolkata')::date
GROUP BY zone_id
ORDER BY motion_events DESC
LIMIT 1;