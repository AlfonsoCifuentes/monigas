-- Cloudflare D1 operational schema for Monigas (P2).
-- Contains ZERO ground-truth tables or evaluation labels.

CREATE TABLE IF NOT EXISTS meta_info (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS customers (
  customer_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  segment TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS providers (
  provider_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  specialty TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
  product_id TEXT PRIMARY KEY,
  name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stations (
  station_id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL REFERENCES customers(customer_id),
  provider_id TEXT NOT NULL REFERENCES providers(provider_id),
  name TEXT NOT NULL,
  region TEXT NOT NULL,
  station_type TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tanks (
  tank_id TEXT PRIMARY KEY,
  station_id TEXT NOT NULL REFERENCES stations(station_id),
  product_id TEXT NOT NULL REFERENCES products(product_id),
  capacity_l INTEGER NOT NULL,
  nominal_sales_l_day INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS equipment (
  equipment_id TEXT PRIMARY KEY,
  station_id TEXT NOT NULL REFERENCES stations(station_id),
  tank_id TEXT,
  equipment_type TEXT NOT NULL,
  latest_date TEXT NOT NULL,
  latest_status TEXT NOT NULL,
  latest_latency_ms INTEGER,
  latest_battery_pct INTEGER,
  offline_days_90d INTEGER NOT NULL DEFAULT 0,
  stale_days_90d INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS work_orders (
  order_id TEXT PRIMARY KEY,
  equipment_id TEXT NOT NULL REFERENCES equipment(equipment_id),
  station_id TEXT NOT NULL REFERENCES stations(station_id),
  opened_at TEXT NOT NULL,
  closed_at TEXT,
  description TEXT NOT NULL,
  status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS daily_reconciliation (
  operational_date TEXT NOT NULL,
  station_id TEXT NOT NULL,
  tank_id TEXT NOT NULL,
  product_id TEXT NOT NULL,
  capacity_l INTEGER NOT NULL,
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
  quality_status TEXT NOT NULL,
  quality_reasons TEXT NOT NULL,
  theoretical_l INTEGER,
  deviation_l INTEGER,
  abs_deviation_l INTEGER,
  deviation_pct REAL,
  cum_theoretical_l INTEGER,
  cum_deviation_l INTEGER,
  cum_window_30d_dev_l INTEGER,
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

CREATE INDEX IF NOT EXISTS idx_d1_dr_station_date ON daily_reconciliation(station_id, operational_date);
CREATE INDEX IF NOT EXISTS idx_d1_dr_alert ON daily_reconciliation(alert_level, operational_date);
CREATE INDEX IF NOT EXISTS idx_d1_dr_quality ON daily_reconciliation(quality_status, operational_date);

CREATE TABLE IF NOT EXISTS raw_movements (
  record_id TEXT PRIMARY KEY,
  movement_kind TEXT NOT NULL, -- 'delivery' | 'adjustment' | 'reading_open' | 'reading_close'
  source_ref TEXT,
  tank_id TEXT NOT NULL,
  station_id TEXT NOT NULL,
  operational_date TEXT NOT NULL,
  event_at TEXT NOT NULL,
  received_at TEXT,
  volume_l INTEGER NOT NULL,
  extra_info TEXT
);

CREATE INDEX IF NOT EXISTS idx_d1_rm_tank_date ON raw_movements(tank_id, operational_date);

CREATE TABLE IF NOT EXISTS incidents (
  incident_id TEXT PRIMARY KEY,
  idempotency_key TEXT UNIQUE NOT NULL,
  station_id TEXT NOT NULL REFERENCES stations(station_id),
  tank_id TEXT NOT NULL REFERENCES tanks(tank_id),
  operational_date TEXT NOT NULL,
  alert_type TEXT NOT NULL,
  deviation_l INTEGER,
  hypothesis TEXT NOT NULL,
  priority TEXT NOT NULL DEFAULT 'Media',
  status TEXT NOT NULL DEFAULT 'Abierta',
  assignee TEXT NOT NULL DEFAULT 'Sin asignar',
  created_at_utc TEXT NOT NULL,
  updated_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS incident_comments (
  comment_id TEXT PRIMARY KEY,
  incident_id TEXT NOT NULL REFERENCES incidents(incident_id) ON DELETE CASCADE,
  author TEXT NOT NULL,
  body TEXT NOT NULL,
  created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS incident_history (
  history_id TEXT PRIMARY KEY,
  incident_id TEXT NOT NULL REFERENCES incidents(incident_id) ON DELETE CASCADE,
  field_changed TEXT NOT NULL,
  old_value TEXT,
  new_value TEXT NOT NULL,
  changed_by TEXT NOT NULL,
  changed_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS simulated_comms (
  comm_id TEXT PRIMARY KEY,
  incident_id TEXT REFERENCES incidents(incident_id) ON DELETE SET NULL,
  station_id TEXT NOT NULL REFERENCES stations(station_id),
  recipient_type TEXT NOT NULL, -- 'cliente' | 'mantenimiento'
  recipient_name TEXT NOT NULL,
  channel TEXT NOT NULL,
  subject TEXT NOT NULL,
  body TEXT NOT NULL,
  created_at_utc TEXT NOT NULL,
  is_simulated INTEGER NOT NULL DEFAULT 1
);
