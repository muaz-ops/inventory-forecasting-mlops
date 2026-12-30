# Database Schema v1.2

Version 1.2 | December 2026

This is the agreed list of tables and columns, so the website, the data loaders and the models use the same names. It is not frozen. When a column changes, update this file and add a line to the change log at the bottom.

## Conventions

- Names are lowercase with underscores.
- Dates are stored as YYYY-MM-DD. Date and time values use Asia/Karachi.
- Prices are in PKR. Quantities are whole units.
- The database is chosen with DATABASE_URL. Only SQLite is implemented so far (MySQL can be added later).
- Flags are 0 or 1, rain is 0 or more, and temp_max is not below temp_min. The database enforces these.

## products

| Column | Type | Notes |
|---|---|---|
| product_id | integer, primary key | |
| name | text | |
| category | text | used by KNN and holiday multipliers |
| unit_price | number | must be 0 or more |
| pack_size | integer | size in grams or millilitres, used by KNN |
| supplier_lead_days | integer | days from order to delivery |
| created_date | date | history length is counted from here |
| is_active | integer | 1 or 0 |

## sales

One row per product per day.

| Column | Type | Notes |
|---|---|---|
| sale_id | integer, primary key | |
| product_id | integer | refers to products |
| sale_date | date | |
| quantity_sold | integer | 0 or more |
| unit_price | number | price on that day |
| promo_flag | integer | 1 if on promotion |

Unique: product_id + sale_date.

## stock_log

One row per product per day.

| Column | Type | Notes |
|---|---|---|
| stock_id | integer, primary key | |
| product_id | integer | refers to products |
| log_date | date | |
| stock_on_hand | integer | 0 or more, end of day |
| is_stockout | integer | 1 if the stock reached zero that day |

Unique: product_id + log_date. Days with is_stockout = 1 are left out when the forecast model is trained.

## purchase_orders

Used to know how much stock is already on order, so the same reorder alert is not repeated every night.

| Column | Type | Notes |
|---|---|---|
| order_id | integer, primary key | |
| product_id | integer | refers to products |
| order_date | date | |
| expected_date | date | |
| quantity_ordered | integer | more than 0 |
| status | text | ordered, received or cancelled |
| received_date | date | empty until received |

## calendar_days

| Column | Type | Notes |
|---|---|---|
| calendar_date | date, primary key | |
| is_public_holiday | integer | 1 or 0 |
| holiday_name | text | |
| is_ramadan | integer | 1 or 0 |
| is_eid | integer | 1 or 0 |
| hijri_date | text | optional, left empty for now |
| source | text | api, csv or manual |
| updated_at | datetime | |

Where each day's values come from is stored in source, in this order of priority: manual (manual_calendar.csv), then csv (the public holiday file), then api (Aladhan). If Aladhan and its saved copy are both missing, the approximate dates from islamic_events_fallback.csv are used and the rows are marked csv. Manual entries are re-applied on every build, so a data fetch never overwrites them. In manual_calendar.csv a blank cell means keep the API value. If an Eid and a public holiday fall on the same day, both names are shown, joined by a slash.

## weather_daily

One shop location, set in the settings file.

| Column | Type | Notes |
|---|---|---|
| weather_date | date | |
| is_forecast | integer | 1 for forecast, 0 for observed |
| temp_max | number | degrees Celsius |
| temp_min | number | degrees Celsius |
| rain_mm | number | |
| fetched_at | datetime | |

Primary key: weather_date + is_forecast. Open-Meteo uses the same variable names for forecast and history, so one loader handles both.

## forecasts

| Column | Type | Notes |
|---|---|---|
| forecast_id | integer, primary key | |
| run_id | integer | refers to pipeline_runs |
| product_id | integer | refers to products |
| target_date | date | the day being predicted |
| predicted_units | number | never below 0 |
| method | text | regression, moving_average or knn |
| is_low_confidence | integer | 1 for new products |

Unique: run_id + product_id + target_date.

## product_status

One row per product per run.

| Column | Type | Notes |
|---|---|---|
| status_id | integer, primary key | |
| run_id | integer | refers to pipeline_runs |
| product_id | integer | refers to products |
| stockout_probability | number | 0 to 1 |
| movement_class | text | fast, normal or stuck |
| suggested_reorder_qty | integer | 0 or more, rounded up |

Unique: run_id + product_id.

## alerts

| Column | Type | Notes |
|---|---|---|
| alert_id | integer, primary key | |
| run_id | integer | refers to pipeline_runs, required |
| product_id | integer | refers to products |
| alert_type | text | stockout_risk, reorder, demand_spike, slow_stock or low_confidence |
| severity | text | high, medium or low |
| message | text | |
| status | text | open, resolved or auto_closed |
| created_at | datetime | |
| resolved_at | datetime | empty until closed |

No new alert is created if the same type is already open for the same product.

## pipeline_runs

| Column | Type | Notes |
|---|---|---|
| run_id | integer, primary key | |
| triggered_by | text | scheduled or manual |
| started_at | datetime | |
| finished_at | datetime | |
| status | text | running, success or failed |
| code_commit | text | Git commit used |
| data_mode | text | synthetic or real |
| parameters_json | text | settings used |
| metrics_json | text | scores for this run |
| model_version | text | |

## CSV files

Seed and input files use the same column names as the tables.

- data/raw/products.csv, sales.csv, stock_log.csv, purchase_orders.csv (generated when DATA_MODE=synthetic, or your own files when DATA_MODE=real)
- data/reference/manual_calendar.csv with columns: calendar_date, is_ramadan, is_eid, note. One row per day that you want to correct by hand, for example when the moon sighting in Pakistan differs from the API.
- data/reference/islamic_events_fallback.csv with columns: event_name, start_date, end_date, note. Approximate Ramadan and Eid dates, used only when the API cannot be reached.
- data/raw/pk_holidays.csv with columns: holiday_date, holiday_name, year_source. One row per date, filled each year from the government's holiday notification. Moon-dependent days (Eid, Ashura, Eid Milad-un-Nabi) are not kept here, they come from the Islamic calendar API or a manual entry.

2026 fixed dates:

| holiday_date | holiday_name |
|---|---|
| 2026-02-05 | Kashmir Day |
| 2026-03-23 | Pakistan Day |
| 2026-05-01 | Labour Day |
| 2026-05-28 | Youm-e-Takbeer |
| 2026-08-14 | Independence Day |
| 2026-11-09 | Allama Iqbal Day |
| 2026-12-25 | Quaid-e-Azam Day / Christmas |

The build prints a warning for any year in the data period that has no rows in pk_holidays.csv. 2025 is not filled yet. It only affects the public holiday flags, not Ramadan and Eid.

## Checks when data is loaded

- No negative prices, quantities or stock.
- No duplicate product and date pairs in sales or stock_log.
- Dates are valid and in the expected range.
- Every product_id exists in products.
- Files and tables have the required columns, and no required cell is empty.

## Change log

- v1, December 2026: first version.
- v1.1, December 2026: renamed pipeline_runs.trigger to triggered_by (trigger is a reserved word in SQL). hijri_date is optional. Added the two extra CSV files and the source priority rule for calendar_days.
- v1.2, December 2026: pack_size now means size in grams or millilitres. pipeline_runs.status can be running. alerts.run_id is required. Added unique and check rules in the database. Moved the two reference CSV files to data/reference.
