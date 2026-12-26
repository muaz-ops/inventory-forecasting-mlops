# Database Schema v1

Version 1 | December 2026

This is the agreed list of tables and columns, so the website, the data loaders and the models use the same names. It is version 1, not frozen. When a column changes, update this file and add a line to the change log at the bottom.

## Conventions

- Names are lowercase with underscores.
- Dates are stored as YYYY-MM-DD. Date and time values use Asia/Karachi.
- Prices are in PKR. Quantities are whole units.
- Works with SQLite or MySQL. The database is chosen with DATABASE_URL.

## products

| Column | Type | Notes |
|---|---|---|
| product_id | integer, primary key | |
| name | text | |
| category | text | used by KNN and holiday multipliers |
| unit_price | number | must be 0 or more |
| pack_size | integer | used by KNN |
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
| hijri_date | text | |
| source | text | api, csv or manual |
| updated_at | datetime | |

A row with source = manual is never overwritten by a data fetch.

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

## alerts

| Column | Type | Notes |
|---|---|---|
| alert_id | integer, primary key | |
| run_id | integer | refers to pipeline_runs |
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
| trigger | text | scheduled or manual |
| started_at | datetime | |
| finished_at | datetime | |
| status | text | success or failed |
| code_commit | text | Git commit used |
| data_mode | text | synthetic or real |
| parameters_json | text | settings used |
| metrics_json | text | scores for this run |
| model_version | text | |

## CSV files

Seed and input files use the same column names as the tables.

- data/raw/products.csv, sales.csv, stock_log.csv, purchase_orders.csv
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

Fill 2025 the same way from that year's notification, so the history is covered.

## Checks when data is loaded

- No negative prices, quantities or stock.
- No duplicate product and date pairs in sales or stock_log.
- Dates are valid and in the expected range.
- Every product_id exists in products.
- Files and tables have the required columns.

## Change log

- v1, December 2026: first version.
