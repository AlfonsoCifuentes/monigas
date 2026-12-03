-- Derived analytical schema for Monigas (P1).
-- Stored in database/monigas_analytics.sqlite; database/monigas.sqlite remains immutable.
-- Contains ZERO ground-truth tables or evaluation labels.

PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;

DROP TABLE IF EXISTS daily_reconciliation;
CREATE TABLE daily_reconciliation (
    operational_date TEXT NOT NULL,
    station_id TEXT NOT NULL,
    tank_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    capacity_l INTEGER NOT NULL,
    nominal_sales_l_day INTEGER NOT NULL,
    opening_l INTEGER,
    deliveries_l INTEGER NOT NULL,
    sales_l INTEGER,
    adjustments_l INTEGER NOT NULL,
    measured_l INTEGER,
    prev_closing_l INTEGER,
    temperature_c REAL,
    opening_count INTEGER NOT NULL,
    closing_count INTEGER NOT NULL,
    sales_count INTEGER NOT NULL,
    sales_unique INTEGER NOT NULL,
    delivery_count INTEGER NOT NULL,
    delivery_unique INTEGER NOT NULL,
    date_errors INTEGER NOT NULL,
    late_sales_count INTEGER NOT NULL,
    late_deliveries_count INTEGER NOT NULL,
    equipment_status TEXT NOT NULL,
    continuity_gap_l INTEGER,
    frozen_sensor_flag INTEGER NOT NULL DEFAULT 0,
    out_of_range_flag INTEGER NOT NULL DEFAULT 0,
    quality_status TEXT NOT NULL,
    quality_reasons TEXT NOT NULL,
    theoretical_l INTEGER,
    deviation_l INTEGER,
    abs_deviation_l INTEGER,
    deviation_pct REAL,
    cum_theoretical_l INTEGER,
    cum_deviation_l INTEGER,
    cum_window_30d_dev_l INTEGER,
    asof_sales_l INTEGER,
    asof_deliveries_l INTEGER,
    asof_deviation_l INTEGER,
    late_impact_l INTEGER,
    rolling_median_21d REAL,
    rolling_mad_21d REAL,
    robust_z REAL,
    ewma_dev REAL,
    cusum_neg REAL,
    cusum_pos REAL,
    temp_z REAL,
    alert_level TEXT NOT NULL,
    alert_type TEXT NOT NULL,
    hypothesis TEXT NOT NULL,
    PRIMARY KEY (tank_id, operational_date)
);

CREATE INDEX idx_dr_station_date ON daily_reconciliation(station_id, operational_date);
CREATE INDEX idx_dr_date_alert ON daily_reconciliation(operational_date, alert_level);
CREATE INDEX idx_dr_quality ON daily_reconciliation(quality_status, operational_date);

DROP TABLE IF EXISTS pipeline_runs;
CREATE TABLE pipeline_runs (
    run_id TEXT PRIMARY KEY,
    started_at_utc TEXT NOT NULL,
    finished_at_utc TEXT NOT NULL,
    source_db TEXT NOT NULL,
    rows_processed INTEGER NOT NULL,
    valid_rows INTEGER NOT NULL,
    review_rows INTEGER NOT NULL,
    alert_rows INTEGER NOT NULL,
    watch_rows INTEGER NOT NULL,
    duration_s REAL NOT NULL,
    engine_version TEXT NOT NULL
);
