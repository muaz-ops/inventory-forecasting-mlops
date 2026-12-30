# Project Charter: AI-Powered Inventory Management System

Owner: Muhammad Muaz | Version 1.1 | December 2026

This is the Step 1 (problem and project planning) document. It is kept short on purpose. If something changes while building, update it and add a line to the change log at the bottom.

## 1. Problem

Small shops order stock by guessing. When the guess is low, a product runs out and sales are lost. When it is high, stock sits unsold and money is blocked. Normal inventory software only records the past, it does not say what to order next.

## 2. What the system does

When the nightly run finishes, the system predicts next week's demand, which products may run out, and which products are likely to stay unsold, so the shop owner knows what to reorder or clear.

The system only recommends. The owner decides and marks alerts as resolved.

## 3. Success: business result and model score

Every model score is paired with a result the shop owner cares about. Numeric targets are set after the baselines are measured in Step 5.

| Model | Model score | Business result |
|---|---|---|
| Demand forecast | MAE, RMSE compared with baselines | Fewer stockout days, less excess stock |
| Stockout risk | Precision, recall, F1 (recall first) | Fewer missed stockouts, fewer ignored or repeated alerts |
| New product estimate | Error compared with the overall average | New products get a usable first estimate |
| Slow-moving stock | Accuracy and confusion matrix | Less stock sitting unsold |

## 4. Models, baselines and fallbacks

| Model | Input | Target | Baseline | Fallback |
|---|---|---|---|---|
| Linear regression (forecast) | recent daily sales, weekday, weather, holiday flags | units sold in the next 7 days | last week's sales, 4-week moving average | use the moving average for that product |
| Logistic regression (stockout) | stock, 7-day average and spread of sales, lead time, holiday flag | stock reaches zero within 7 days (yes or no) | rule: days of cover is less than lead time | use the rule |
| KNN (new product) | category, price, pack size | sales in the first 2 weeks | average of all products | category average |
| Decision tree (slow stock) | past sales stats, stock level, price, category | what happens to the stock in the following period, taken from real later data | always predict the most common class | no slow-stock alert |

**Promotion rule:** a newly trained model replaces the live one only if it beats its baseline and does not do worse than the current model on the same test period. Otherwise the current model stays.

## 5. How it runs

- A scheduled nightly run reads the data, runs the models and saves forecasts, risks and alerts to the database. A Run now button does the same for demos.
- The website only reads saved results. It never trains or predicts while a page loads.
- Products with very little history use the KNN estimate and are marked low confidence. The product's history length is stored so the system knows when to switch to the regression model.

## 6. Data plan

- A single setting, DATA_MODE, switches between synthetic and real data. Both use the same schema (see schema.md).
- Build the synthetic generator first: about 2 years (2025–2026), so Ramadan and Eid appear in both years and holiday multipliers learned on 2025 can be tested on 2026, with weekday patterns, weather effects, promotions, Ramadan and Eid increases (capped at 2.5x combined), zero-stock days and random noise. It will be clearly disclosed in the report.
- If a real shop file arrives, it is loaded in place of the synthetic data. Do not wait more than 3 to 5 days for it.
- Days when stock was zero are marked, because zero sales on those days does not mean zero demand.

## 7. External data

- **Weather:** Open-Meteo. Free for non-commercial use under 10,000 calls a day, no key. The site must show a "Weather data by Open-Meteo.com" link. A real shop using this for business would need a paid plan.
- **Islamic dates (Ramadan, Eid):** Aladhan. Dates are sent as DD-MM-YYYY with calendar method set explicitly to UAQ (Umm al-Qura), because the default changed in 2025. Moon sighting in Pakistan can differ from calculated dates, so manual entries in `data/reference/manual_calendar.csv` always win over the API (approximate fallback dates are stored in `data/reference/islamic_events_fallback.csv`).
- **Public holidays:** a local CSV (`data/raw/pk_holidays.csv`) filled in per year from the government's holiday notification. Nager.Date is not used for Pakistan.
- All API responses are saved in `data/cache` (ignored by Git), so a run still works if the internet is down.

## 8. Constraints and non-goals

- Single-shop prototype. No user accounts, multiple shops, or automatic supplier ordering.
- Free tools only, 8 GB RAM development laptop. Keep Docker and MLflow for Steps 6 and 7.
- All dates and times use Asia/Karachi (UTC+5).
- No passwords or keys in Git. Settings go in a .env file.

## 9. Risks

- Short sales history per product, so forecasts are approximate.
- Recorded sales are not always real demand.
- API downtime or wrong moon-sighting dates.
- Scope too big. MVP first: forecast, stockout alert and Alerts page. KNN and the decision tree come after.

## 10. Tracking

For every run the system records: code commit, data version, parameters, metrics and model version (table pipeline_runs in schema.md).

## 11. Step 1 is done when

- Every model has one input source, one target, one baseline, one metric and one fallback (section 4).
- schema.md (version 1) exists.

## Change log

- v1, December 2026: first version.
- v1.1, December 2026: updated Section 6 to 2 years of synthetic data (2025–2026) with weather, promotions and 2.5x seasonal cap; updated Section 7 to record Aladhan UAQ method, data/reference override/fallback files, data/raw/pk_holidays.csv and data/cache.
