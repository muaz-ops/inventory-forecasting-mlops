-- Database schema v1.2 (SQLite). Keep in sync with docs/schema.md
-- After changing this file during development, delete inventory.db and run the build again.

CREATE TABLE IF NOT EXISTS products (
    product_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    unit_price REAL NOT NULL CHECK (unit_price >= 0),
    pack_size INTEGER NOT NULL CHECK (pack_size >= 1),
    supplier_lead_days INTEGER NOT NULL CHECK (supplier_lead_days >= 1),
    created_date TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

CREATE TABLE IF NOT EXISTS sales (
    sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products (product_id),
    sale_date TEXT NOT NULL,
    quantity_sold INTEGER NOT NULL CHECK (quantity_sold >= 0),
    unit_price REAL NOT NULL CHECK (unit_price >= 0),
    promo_flag INTEGER NOT NULL DEFAULT 0 CHECK (promo_flag IN (0, 1)),
    UNIQUE (product_id, sale_date)
);

CREATE TABLE IF NOT EXISTS stock_log (
    stock_id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products (product_id),
    log_date TEXT NOT NULL,
    stock_on_hand INTEGER NOT NULL CHECK (stock_on_hand >= 0),
    is_stockout INTEGER NOT NULL DEFAULT 0 CHECK (is_stockout IN (0, 1)),
    UNIQUE (product_id, log_date)
);

CREATE TABLE IF NOT EXISTS purchase_orders (
    order_id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products (product_id),
    order_date TEXT NOT NULL,
    expected_date TEXT NOT NULL,
    quantity_ordered INTEGER NOT NULL CHECK (quantity_ordered > 0),
    status TEXT NOT NULL CHECK (status IN ('ordered', 'received', 'cancelled')),
    received_date TEXT
);

CREATE TABLE IF NOT EXISTS calendar_days (
    calendar_date TEXT PRIMARY KEY,
    is_public_holiday INTEGER NOT NULL DEFAULT 0 CHECK (is_public_holiday IN (0, 1)),
    holiday_name TEXT,
    is_ramadan INTEGER NOT NULL DEFAULT 0 CHECK (is_ramadan IN (0, 1)),
    is_eid INTEGER NOT NULL DEFAULT 0 CHECK (is_eid IN (0, 1)),
    hijri_date TEXT,
    source TEXT NOT NULL CHECK (source IN ('api', 'csv', 'manual')),
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS weather_daily (
    weather_date TEXT NOT NULL,
    is_forecast INTEGER NOT NULL CHECK (is_forecast IN (0, 1)),
    temp_max REAL,
    temp_min REAL,
    rain_mm REAL CHECK (rain_mm IS NULL OR rain_mm >= 0),
    fetched_at TEXT,
    PRIMARY KEY (weather_date, is_forecast),
    CHECK (temp_max IS NULL OR temp_min IS NULL OR temp_max >= temp_min)
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    triggered_by TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL CHECK (status IN ('running', 'success', 'failed')),
    code_commit TEXT,
    data_mode TEXT,
    parameters_json TEXT,
    metrics_json TEXT,
    model_version TEXT
);

CREATE TABLE IF NOT EXISTS forecasts (
    forecast_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES pipeline_runs (run_id),
    product_id INTEGER NOT NULL REFERENCES products (product_id),
    target_date TEXT NOT NULL,
    predicted_units REAL NOT NULL CHECK (predicted_units >= 0),
    method TEXT NOT NULL,
    is_low_confidence INTEGER NOT NULL DEFAULT 0 CHECK (is_low_confidence IN (0, 1)),
    UNIQUE (run_id, product_id, target_date)
);

CREATE TABLE IF NOT EXISTS product_status (
    status_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES pipeline_runs (run_id),
    product_id INTEGER NOT NULL REFERENCES products (product_id),
    stockout_probability REAL CHECK (stockout_probability IS NULL OR (stockout_probability >= 0 AND stockout_probability <= 1)),
    movement_class TEXT,
    suggested_reorder_qty INTEGER CHECK (suggested_reorder_qty IS NULL OR suggested_reorder_qty >= 0),
    UNIQUE (run_id, product_id)
);

CREATE TABLE IF NOT EXISTS alerts (
    alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES pipeline_runs (run_id),
    product_id INTEGER NOT NULL REFERENCES products (product_id),
    alert_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL,
    resolved_at TEXT
);
