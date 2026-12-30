import math
from datetime import timedelta

import numpy as np
import pandas as pd

# name, category, price (PKR), size in grams or millilitres, average units sold per day, supplier lead days
PRODUCTS = [
    ("Cola 1.5L", "Cold Drinks", 190, 1500, 14, 2),
    ("Cola 345ml", "Cold Drinks", 70, 345, 22, 2),
    ("Lemon Soda 1.5L", "Cold Drinks", 180, 1500, 9, 2),
    ("Orange Drink 250ml", "Cold Drinks", 50, 250, 12, 2),
    ("Mineral Water 1.5L", "Cold Drinks", 90, 1500, 25, 2),
    ("Energy Drink 250ml", "Cold Drinks", 220, 250, 3, 3),
    ("Fresh Milk 1L", "Dairy", 250, 1000, 30, 1),
    ("Yogurt 1kg", "Dairy", 320, 1000, 10, 1),
    ("Butter 200g", "Dairy", 450, 200, 4, 2),
    ("Cream 200ml", "Dairy", 160, 200, 5, 1),
    ("Cheese Slices 200g", "Dairy", 520, 200, 2, 3),
    ("Rice 5kg", "Staples", 2100, 5000, 3.5, 3),
    ("Wheat Flour 10kg", "Staples", 1500, 10000, 5, 3),
    ("Sugar 1kg", "Staples", 190, 1000, 12, 3),
    ("Cooking Oil 1L", "Staples", 520, 1000, 9, 3),
    ("Lentils 1kg", "Staples", 360, 1000, 4, 3),
    ("Salt 800g", "Staples", 60, 800, 6, 4),
    ("Chickpeas 1kg", "Staples", 380, 1000, 2.5, 3),
    ("Potato Chips Large", "Snacks", 150, 150, 12, 3),
    ("Potato Chips Small", "Snacks", 50, 40, 20, 3),
    ("Biscuits Family Pack", "Snacks", 120, 300, 14, 3),
    ("Chocolate Bar", "Snacks", 100, 45, 10, 3),
    ("Instant Noodles", "Snacks", 70, 70, 11, 3),
    ("Nimko Mix 200g", "Snacks", 130, 200, 5, 3),
    ("Tea 430g", "Tea and Coffee", 780, 430, 4, 3),
    ("Tea Sachets 25 pack", "Tea and Coffee", 250, 50, 3, 3),
    ("Instant Coffee 50g", "Tea and Coffee", 450, 50, 1.2, 4),
    ("Tea Whitener 400g", "Tea and Coffee", 520, 400, 3, 3),
    ("Soap", "Personal Care", 130, 100, 6, 3),
    ("Shampoo 180ml", "Personal Care", 380, 180, 2, 4),
    ("Toothpaste 100g", "Personal Care", 220, 100, 4, 3),
    ("Face Wash 150ml", "Personal Care", 550, 150, 0.8, 4),
    ("Deodorant 150ml", "Personal Care", 480, 150, 0.7, 4),
    ("Detergent 1kg", "Cleaning", 450, 1000, 4, 3),
    ("Dishwash Liquid 500ml", "Cleaning", 280, 500, 3, 3),
    ("Floor Cleaner 1L", "Cleaning", 360, 1000, 1.2, 4),
    ("Bleach 1L", "Cleaning", 200, 1000, 1.0, 4),
    ("Dates 500g", "Sweets and Dry Fruits", 850, 500, 2.0, 3),
    ("Vermicelli 200g", "Sweets and Dry Fruits", 90, 200, 3, 3),
    ("Almonds 250g", "Sweets and Dry Fruits", 1400, 250, 0.6, 4),
]

# products added to the shop recently: days of history before the end of the period
NEW_PRODUCTS = {
    "Cheese Slices 200g": 140,
    "Energy Drink 250ml": 115,
    "Face Wash 150ml": 80,
    "Almonds 250g": 55,
    "Floor Cleaner 1L": 28,
}

WEEKDAY_FACTOR = [0.95, 0.95, 0.95, 1.0, 1.15, 1.2, 1.1]  # Monday to Sunday
MONTHLY_TEMP_MAX = {1: 19, 2: 22, 3: 28, 4: 35, 5: 40, 6: 41, 7: 37, 8: 35, 9: 35, 10: 33, 11: 27, 12: 21}
TEMP_SENSITIVITY = {"Cold Drinks": 0.04, "Tea and Coffee": -0.015}
RAMADAN_FACTOR = {"Cold Drinks": 1.3, "Dairy": 1.25, "Staples": 1.5, "Snacks": 1.2,
                  "Tea and Coffee": 1.1, "Personal Care": 1.0, "Cleaning": 1.1, "Sweets and Dry Fruits": 1.8}
PRE_FITR_FACTOR = {"Staples": 1.3, "Sweets and Dry Fruits": 1.4, "Personal Care": 1.4,
                   "Cleaning": 1.3, "Snacks": 1.2}
PRE_ADHA_FACTOR = {"Staples": 1.25, "Cleaning": 1.2}
EID_DAY_FACTOR = {"Sweets and Dry Fruits": 1.2, "Dairy": 1.2}
SALES_COLUMNS = ["product_id", "sale_date", "quantity_sold", "unit_price", "promo_flag"]
STOCK_COLUMNS = ["product_id", "log_date", "stock_on_hand", "is_stockout"]
ORDER_COLUMNS = ["order_id", "product_id", "order_date", "expected_date",
                 "quantity_ordered", "status", "received_date"]
MAX_SEASONAL_FACTOR = 2.5
COVER_DAYS = {"Dairy": 4}          # days of sales ordered at a time, 14 for everything else
REVIEW_EVERY_DAYS = {"Dairy": 2}   # how often the owner checks stock, 5 days for everything else
PROMO_CHANCE = 0.04
PROMO_DEMAND = 1.3
PROMO_DISCOUNT = 0.9


def day_flags(events):
    """Sets of dates for the Ramadan and Eid effects."""
    flags = {"ramadan": set(), "eid": set(), "pre_fitr": set(), "pre_adha": set()}
    for name, first, last in events:
        day = first
        while day <= last:
            if name == "Ramadan":
                flags["ramadan"].add(day)
            else:
                flags["eid"].add(day)
            day += timedelta(days=1)
        if name == "Eid ul Fitr":
            for back in range(1, 8):
                flags["pre_fitr"].add(first - timedelta(days=back))
        if name == "Eid ul Adha":
            for back in range(1, 6):
                flags["pre_adha"].add(first - timedelta(days=back))
    return flags


def temperature_lookup(weather):
    lookup = {}
    for row in weather.itertuples():
        if pd.notna(row.temp_max):
            lookup[row.weather_date] = float(row.temp_max)
    return lookup


def demand_multiplier(category, day, temp, flags):
    factor = WEEKDAY_FACTOR[day.weekday()]

    sensitivity = TEMP_SENSITIVITY.get(category, 0.0)
    if sensitivity > 0:
        factor *= min(max(1 + sensitivity * (temp - 28), 0.6), 1.8)
    elif sensitivity < 0:
        factor *= min(max(1 + sensitivity * (temp - 28), 0.7), 1.3)

    seasonal = 1.0
    if day in flags["ramadan"]:
        seasonal *= RAMADAN_FACTOR.get(category, 1.0)
    if day in flags["pre_fitr"]:
        seasonal *= PRE_FITR_FACTOR.get(category, 1.1)
    if day in flags["pre_adha"]:
        seasonal *= PRE_ADHA_FACTOR.get(category, 1.0)
    if day in flags["eid"]:
        seasonal *= EID_DAY_FACTOR.get(category, 0.7)
    return factor * min(seasonal, MAX_SEASONAL_FACTOR)


def build_products(start, end, rng):
    rows = []
    for number, (name, category, price, pack, rate, lead) in enumerate(PRODUCTS, start=1):
        if name in NEW_PRODUCTS:
            created = max(end - timedelta(days=NEW_PRODUCTS[name]), start)
        else:
            created = start - timedelta(days=30)
        rows.append({
            "product_id": number,
            "name": name,
            "category": category,
            "unit_price": float(price),
            "pack_size": pack,
            "supplier_lead_days": lead,
            "created_date": created.isoformat(),
            "is_active": 1,
            "_rate": rate * rng.uniform(0.85, 1.15),
        })
    return rows


def generate(weather, events, start, end, seed):
    """Builds the four raw tables. Same seed and inputs give the same data."""
    start = pd.Timestamp(start).date()
    end = pd.Timestamp(end).date()
    if end < start:
        raise ValueError("DATA_END must not be before DATA_START")

    rng = np.random.default_rng(seed)
    flags = day_flags(events)
    temps = temperature_lookup(weather)
    products = build_products(start, end, rng)

    sales_rows, stock_rows, order_rows = [], [], []
    order_id = 0

    for product in products:
        category = product["category"]
        lead = product["supplier_lead_days"]
        rate = product["_rate"]
        first_day = max(pd.Timestamp(product["created_date"]).date(), start)
        days = [first_day + timedelta(days=i) for i in range((end - first_day).days + 1)]
        if not days:
            continue

        trend_slope = rng.uniform(-0.1, 0.1)
        promo_draws = rng.random(len(days)) < PROMO_CHANCE
        noise = rng.gamma(20, 1 / 20, len(days))

        lam = np.zeros(len(days))
        for i, day in enumerate(days):
            temp = temps.get(day.isoformat(), MONTHLY_TEMP_MAX[day.month])
            lam[i] = rate * demand_multiplier(category, day, temp, flags)
            lam[i] *= 1 + trend_slope * (i / max(len(days) - 1, 1))
            if promo_draws[i]:
                lam[i] *= PROMO_DEMAND
        demand = rng.poisson(lam * noise)

        review_every = REVIEW_EVERY_DAYS.get(category, 5)
        reorder_point = math.ceil(rate * (lead + 2))
        order_quantity = max(math.ceil(rate * COVER_DAYS.get(category, 14)), 3)
        stock = math.ceil(rate * 7) + 2
        review_offset = int(rng.integers(0, review_every))
        open_orders = []

        for i, day in enumerate(days):
            for order in [o for o in open_orders if o["arrival"] <= day]:
                stock += order["quantity"]
                order["row"]["status"] = "received"
                order["row"]["received_date"] = day.isoformat()
                open_orders.remove(order)

            sold = int(min(demand[i], stock))
            stock -= sold
            price = product["unit_price"] * (PROMO_DISCOUNT if promo_draws[i] else 1.0)

            sales_rows.append({
                "product_id": product["product_id"],
                "sale_date": day.isoformat(),
                "quantity_sold": sold,
                "unit_price": round(price, 2),
                "promo_flag": int(promo_draws[i]),
            })
            stock_rows.append({
                "product_id": product["product_id"],
                "log_date": day.isoformat(),
                "stock_on_hand": int(stock),
                "is_stockout": int(stock == 0),
            })

            if (i + review_offset) % review_every == 0:
                on_order = sum(o["quantity"] for o in open_orders)
                if stock + on_order <= reorder_point:
                    order_id += 1
                    delay = int(rng.choice([0, 0, 0, 1, 2]))
                    expected = day + timedelta(days=lead)
                    row = {
                        "order_id": order_id,
                        "product_id": product["product_id"],
                        "order_date": day.isoformat(),
                        "expected_date": expected.isoformat(),
                        "quantity_ordered": order_quantity,
                        "status": "ordered",
                        "received_date": None,
                    }
                    order_rows.append(row)
                    open_orders.append({"arrival": expected + timedelta(days=delay),
                                        "quantity": order_quantity, "row": row})

    products_table = pd.DataFrame(products).drop(columns=["_rate"])
    return {
        "products": products_table,
        "sales": pd.DataFrame(sales_rows, columns=SALES_COLUMNS),
        "stock_log": pd.DataFrame(stock_rows, columns=STOCK_COLUMNS),
        "purchase_orders": pd.DataFrame(order_rows, columns=ORDER_COLUMNS),
    }


def write_csvs(tables, raw_dir):
    raw_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(raw_dir / f"{name}.csv", index=False, encoding="utf-8")
