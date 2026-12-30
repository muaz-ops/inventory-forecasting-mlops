# Step 3: Data Pipeline

One command builds the whole database:

    python -m src.build_data

Options: `--offline` (no internet, use saved copies), `--regenerate` (make the synthetic CSV files again).

## What it does

1. **Weather and calendar.** Daily weather for the shop location from Open-Meteo, and Ramadan and Eid dates from the Aladhan API (calendar method UAQ). Every good answer is saved in `data/cache`, which Git ignores. If the internet or an API fails, the saved copy is used. If there is none, the build continues and prints a warning.
2. **Shop data.** With `DATA_MODE=synthetic` the generator makes 40 products over the period `DATA_START` to `DATA_END` (default 2025-01-01 to 2026-12-25), with weekday patterns, Ramadan and Eid effects, weather effects on cold drinks, promotions, stockouts and purchase orders. The same seed gives the same data. The files are made again automatically when the settings, the weather availability or the calendar source change. With `DATA_MODE=real` your own CSV files in `data/raw` are used.
3. **Validation.** Negative values, empty cells, duplicates, unknown products, bad or future dates and wrong order data stop the run. Softer problems are shown as warnings.
4. **Loading.** The tables are replaced in one transaction, so a failed load leaves the old data in place. The forecast, status and alert tables are cleared too, because they are made from the data and the next pipeline run creates them again.
5. **Run log.** Each run is saved in `pipeline_runs` with the Git commit, whether the working tree had uncommitted changes, the settings and the row counts.

## Files

- `data/raw/pk_holidays.csv`: public holidays, one row per date, filled per year.
- `data/reference/manual_calendar.csv`: your corrections for Ramadan and Eid when the moon sighting differs from the API. A blank cell keeps the API value.
- `data/reference/islamic_events_fallback.csv`: approximate dates used only when the API and its saved copy are both missing.
- `data/raw/*.csv` (products, sales, stock_log, purchase_orders): generated or your own, not in Git.
- `inventory.db`: the database, not in Git. After changing `src/schema.sql`, delete it and build again.

## Synthetic data assumptions

The demand patterns are assumptions made for this project: weekday factors, Ramadan and Eid multipliers per category (capped at 2.5 together), a temperature effect on cold drinks and tea, and about 4% promotion days. The shop checks stock every 5 days (every 2 days for dairy). About 10% of product-days end with zero stock, so the stockout model has enough examples. Two years of data are generated so that Ramadan and Eid appear in both 2025 and 2026, which allows a holiday multiplier learned on one year to be tested on the next.
