import pandas as pd

from src import config

REQUIRED_COLUMNS = {
    "products": ["product_id", "name", "category", "unit_price", "pack_size",
                 "supplier_lead_days", "created_date", "is_active"],
    "sales": ["product_id", "sale_date", "quantity_sold", "unit_price", "promo_flag"],
    "stock_log": ["product_id", "log_date", "stock_on_hand", "is_stockout"],
    "purchase_orders": ["order_id", "product_id", "order_date", "expected_date",
                        "quantity_ordered", "status", "received_date"],
}


OPTIONAL_COLUMNS = {"purchase_orders": ["received_date"]}


def check_dates(table, column, name, errors, today):
    parsed = pd.to_datetime(table[column], format="%Y-%m-%d", errors="coerce")
    bad = int(parsed.isna().sum())
    if bad:
        errors.append(f"{name}.{column}: {bad} dates are missing or not in YYYY-MM-DD format")
        return parsed
    future = int((parsed.dt.date > today).sum())
    if future:
        errors.append(f"{name}.{column}: {future} dates are in the future")
    return parsed


def check_duplicates(table, keys, name, errors):
    count = int(table.duplicated(subset=keys).sum())
    if count:
        errors.append(f"{name}: {count} duplicate rows for {' + '.join(keys)}")


def check_not_negative(table, columns, name, errors):
    for column in columns:
        count = int((table[column] < 0).sum())
        if count:
            errors.append(f"{name}.{column}: {count} negative values")


def check_known_products(table, product_ids, name, errors):
    count = int((~table["product_id"].isin(product_ids)).sum())
    if count:
        errors.append(f"{name}: {count} rows have a product_id that is not in products")


def validate_raw(tables, today=None):
    """Checks the four raw tables before they are loaded.
    Returns (errors, warnings). Any error stops the pipeline."""
    today = today or config.today_local()
    errors, warnings = [], []

    for name, columns in REQUIRED_COLUMNS.items():
        if name not in tables:
            errors.append(f"{name}: table is missing")
            continue
        missing = [c for c in columns if c not in tables[name].columns]
        if missing:
            errors.append(f"{name}: missing columns {missing}")
    if errors:
        return errors, warnings

    for name, columns in REQUIRED_COLUMNS.items():
        for column in columns:
            if column in OPTIONAL_COLUMNS.get(name, []):
                continue
            empty = int(tables[name][column].isna().sum())
            if empty:
                errors.append(f"{name}.{column}: {empty} empty cells")
    if errors:
        return errors, warnings

    products = tables["products"]
    sales = tables["sales"]
    stock = tables["stock_log"]
    orders = tables["purchase_orders"]
    product_ids = set(products["product_id"])

    check_duplicates(products, ["product_id"], "products", errors)
    check_not_negative(products, ["unit_price"], "products", errors)
    if int((products["pack_size"] < 1).sum()):
        errors.append("products.pack_size: values below 1")
    if int((products["supplier_lead_days"] < 1).sum()):
        errors.append("products.supplier_lead_days: values below 1")
    created = check_dates(products, "created_date", "products", errors, today)

    check_dates(sales, "sale_date", "sales", errors, today)
    check_duplicates(sales, ["product_id", "sale_date"], "sales", errors)
    check_not_negative(sales, ["quantity_sold", "unit_price"], "sales", errors)
    check_known_products(sales, product_ids, "sales", errors)

    check_dates(stock, "log_date", "stock_log", errors, today)
    check_duplicates(stock, ["product_id", "log_date"], "stock_log", errors)
    check_not_negative(stock, ["stock_on_hand"], "stock_log", errors)
    check_known_products(stock, product_ids, "stock_log", errors)

    order_dates = check_dates(orders, "order_date", "purchase_orders", errors, today)
    expected = pd.to_datetime(orders["expected_date"], format="%Y-%m-%d", errors="coerce")
    if int(expected.isna().sum()):
        errors.append("purchase_orders.expected_date: missing or invalid dates")
    elif int((expected < order_dates).sum()):
        errors.append("purchase_orders: expected_date is before order_date")
    check_duplicates(orders, ["order_id"], "purchase_orders", errors)
    check_known_products(orders, product_ids, "purchase_orders", errors)
    if int((orders["quantity_ordered"] <= 0).sum()):
        errors.append("purchase_orders.quantity_ordered: values of 0 or less")
    if int((~orders["status"].isin(["ordered", "received", "cancelled"])).sum()):
        errors.append("purchase_orders.status: must be ordered, received or cancelled")
    received_without_date = (orders["status"] == "received") & orders["received_date"].isna()
    if int(received_without_date.sum()):
        errors.append("purchase_orders: received orders without a received_date")

    if errors:
        return errors, warnings

    # softer checks: reported but they do not stop the run
    sale_dates = pd.to_datetime(sales["sale_date"])
    first_created = dict(zip(products["product_id"], created))
    before_created = int((sale_dates < sales["product_id"].map(first_created)).sum())
    if before_created:
        warnings.append(f"sales: {before_created} rows are dated before the product was created")

    flag_mismatch = int(((stock["stock_on_hand"] == 0).astype(int) != stock["is_stockout"]).sum())
    if flag_mismatch:
        warnings.append(f"stock_log: {flag_mismatch} rows where is_stockout does not match stock_on_hand")

    return errors, warnings


def validate_database(conn, start, end):
    """Checks after loading: coverage of weather and calendar for the data period."""
    warnings = []
    days = pd.date_range(start, end).strftime("%Y-%m-%d")
    weather = {r[0] for r in conn.execute("SELECT weather_date FROM weather_daily")}
    missing_weather = sum(1 for d in days if d not in weather)
    if missing_weather:
        warnings.append(f"weather_daily: {missing_weather} of {len(days)} days have no weather. "
                        "Run again with internet to fill them")
    calendar = {r[0] for r in conn.execute("SELECT calendar_date FROM calendar_days")}
    missing_calendar = sum(1 for d in days if d not in calendar)
    if missing_calendar:
        warnings.append(f"calendar_days: {missing_calendar} days are missing")
    return warnings


def check_holiday_years(holidays, start, end):
    """Warn when a year in the data period has no public holidays listed in pk_holidays.csv."""
    listed = {str(d)[:4] for d in holidays["holiday_date"]}
    warnings = []
    for year in range(pd.Timestamp(start).year, pd.Timestamp(end).year + 1):
        if str(year) not in listed:
            warnings.append(f"pk_holidays.csv has no holidays for {year}. Add them from that year's government notification")
    return warnings


def check_period(tables, start, end):
    """Warn when the sales dates do not match DATA_START and DATA_END."""
    dates = pd.to_datetime(tables["sales"]["sale_date"], errors="coerce")
    warnings = []
    if dates.min() < pd.Timestamp(start) or dates.max() > pd.Timestamp(end):
        warnings.append(f"sales dates ({dates.min().date()} to {dates.max().date()}) are outside "
                        f"DATA_START and DATA_END ({start} to {end})")
    return warnings
