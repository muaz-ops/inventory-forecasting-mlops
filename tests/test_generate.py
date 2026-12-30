from datetime import date, timedelta

import pandas as pd

from src.generate_synthetic import MAX_SEASONAL_FACTOR, day_flags, demand_multiplier, generate
from src.validate_data import validate_raw

EVENTS = [
    ("Ramadan", date(2026, 2, 19), date(2026, 3, 20)),
    ("Eid ul Fitr", date(2026, 3, 21), date(2026, 3, 23)),
    ("Eid ul Adha", date(2026, 5, 27), date(2026, 5, 29)),
]
START, END = "2025-12-01", "2026-04-30"
NO_WEATHER = pd.DataFrame(columns=["weather_date", "temp_max"])


def make(seed=1, weather=NO_WEATHER):
    return generate(weather, EVENTS, START, END, seed)


def constant_weather(temperature):
    days = pd.date_range(START, END).strftime("%Y-%m-%d")
    return pd.DataFrame({"weather_date": days, "temp_max": temperature})


def category_total(tables, category):
    ids = tables["products"].loc[tables["products"]["category"] == category, "product_id"]
    return int(tables["sales"].loc[tables["sales"]["product_id"].isin(ids), "quantity_sold"].sum())


def test_same_seed_gives_same_data():
    first, second = make(1), make(1)
    for name in first:
        assert first[name].equals(second[name])


def test_different_seed_gives_different_data():
    assert not make(1)["sales"].equals(make(2)["sales"])


def test_generated_data_passes_validation():
    errors, _ = validate_raw(make(), today=date(2026, 12, 26))
    assert errors == []


def test_stock_never_negative_and_flag_matches():
    stock = make()["stock_log"]
    assert (stock["stock_on_hand"] >= 0).all()
    assert ((stock["stock_on_hand"] == 0).astype(int) == stock["is_stockout"]).all()


def test_there_are_some_stockout_days():
    assert make()["stock_log"]["is_stockout"].sum() > 0


def test_new_products_have_shorter_history():
    days = make()["sales"].groupby("product_id")["sale_date"].count()
    assert days.min() < days.max()


def test_sales_and_stock_rows_line_up():
    tables = make()
    sales = tables["sales"][["product_id", "sale_date"]].reset_index(drop=True)
    stock = tables["stock_log"][["product_id", "log_date"]].rename(columns={"log_date": "sale_date"}).reset_index(drop=True)
    assert sales.equals(stock)


def test_orders_have_sensible_dates():
    orders = make()["purchase_orders"]
    assert len(orders) > 0
    assert (orders["expected_date"] >= orders["order_date"]).all()
    received = orders[orders["status"] == "received"]
    assert (received["received_date"] >= received["order_date"]).all()
    assert received["received_date"].notna().all()


def test_hot_weather_sells_more_cold_drinks():
    hot = category_total(make(1, constant_weather(40)), "Cold Drinks")
    cold = category_total(make(1, constant_weather(15)), "Cold Drinks")
    assert hot > cold


def test_ramadan_raises_staples_sales():
    tables = make()
    ids = tables["products"].loc[tables["products"]["category"] == "Staples", "product_id"]
    sales = tables["sales"][tables["sales"]["product_id"].isin(ids)].copy()
    dates = pd.to_datetime(sales["sale_date"]).dt.date
    in_ramadan = (dates >= date(2026, 2, 19)) & (dates <= date(2026, 3, 20))
    assert sales.loc[in_ramadan, "quantity_sold"].mean() > sales.loc[~in_ramadan, "quantity_sold"].mean()


def test_seasonal_effects_are_capped():
    flags = day_flags(EVENTS)
    stacked_day = date(2026, 3, 15)  # inside Ramadan and in the week before Eid ul Fitr
    assert stacked_day in flags["ramadan"] and stacked_day in flags["pre_fitr"]
    weekday_factor = 1.2
    value = demand_multiplier("Sweets and Dry Fruits", stacked_day, 28, flags)
    assert value <= weekday_factor * MAX_SEASONAL_FACTOR * 1.0001


def test_milk_is_not_ordered_in_huge_quantities():
    tables = make()
    milk_id = int(tables["products"].loc[tables["products"]["name"] == "Fresh Milk 1L", "product_id"].iloc[0])
    orders = tables["purchase_orders"]
    assert orders.loc[orders["product_id"] == milk_id, "quantity_ordered"].max() < 200


def test_pack_size_is_a_real_size():
    sizes = make()["products"]["pack_size"]
    assert sizes.nunique() > 10
