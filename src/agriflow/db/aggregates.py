"""TimescaleDB continuous aggregate: daily soil moisture per field and depth.

The SQL lives here so the migration and the database tests create exactly the same view.

A continuous aggregate is a materialized view that TimescaleDB keeps up to date in the
background. The refresh policy below re-computes the last 30 days of buckets every hour,
leaving the most recent hour alone because readings for it may still be arriving.
"""

SOIL_MOISTURE_DAILY = "soil_moisture_daily"

CREATE_SOIL_MOISTURE_DAILY_SQL = f"""
CREATE MATERIALIZED VIEW {SOIL_MOISTURE_DAILY}
WITH (timescaledb.continuous) AS
SELECT
    field_id,
    depth_cm,
    time_bucket(INTERVAL '1 day', observed_at) AS day,
    avg(moisture_pct) AS mean_pct,
    min(moisture_pct) AS min_pct,
    max(moisture_pct) AS max_pct,
    count(*) AS readings
FROM soil_moisture_readings
GROUP BY field_id, depth_cm, day
WITH NO DATA
"""

ADD_SOIL_MOISTURE_DAILY_POLICY_SQL = f"""
SELECT add_continuous_aggregate_policy(
    '{SOIL_MOISTURE_DAILY}',
    start_offset => INTERVAL '30 days',
    end_offset => INTERVAL '1 hour',
    schedule_interval => INTERVAL '1 hour'
)
"""

DROP_SOIL_MOISTURE_DAILY_SQL = f"DROP MATERIALIZED VIEW IF EXISTS {SOIL_MOISTURE_DAILY} CASCADE"
