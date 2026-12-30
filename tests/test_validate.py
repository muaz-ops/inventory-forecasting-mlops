from datetime import date

import pandas as pd

from src.validate_data import check_holiday_years, validate_raw

TODAY = date(2026, 12, 26)


def small_tables():
    products = pd.DataFrame({
        "product_id": [1, 2], "name": ["A", "B"], "category": ["x", "x"],
        "unit_price": [10.0, 20.0], "pack_size": [100, 500], "supplier_lead_days": [2, 3],
        "created_date": ["2026-01-01", "2026-01-01"], "is_active": [1, 1],
    })
    sales = pd.DataFrame({
        "product_id": [1, 1, 2], "sale_date": ["2026-01-02", "2026-01-03", "2026-01-02"],
        "quantity_sold": [3, 0, 5], "unit_price": [10.0, 10.0, 20.0], "promo_flag": [0, 0, 0],
    })
    stock = pd.DataFrame({
        "product_id": [1, 1, 2], "log_date": ["2026-01-02", "2026-01-03", "2026-01-02"],
        "stock_on_hand": [7, 0, 4], "is_stockout": [0, 1, 0],
    })
    orders = pd.DataFrame({
        "order_id": [1], "product_id": [1], "order_date": ["2026-01-03"],
        "expected_date": ["2026-01-05"], "quantity_ordered": [20], "status": ["ordered"],
        "received_date": [None],
    })
    return {"products": products, "sales": sales, "stock_log": stock, "purchase_orders": orders}


def errors_for(tables):
    errors, _ = validate_raw(tables, today=TODAY)
    return errors


def test_clean_data_passes():
    errors, warnings = validate_raw(small_tables(), today=TODAY)
    assert errors == []
    assert warnings == []


def test_negative_stock_is_an_error():
    tables = small_tables()
    tables["stock_log"].loc[0, "stock_on_hand"] = -1
    assert any("negative" in m for m in errors_for(tables))


def test_negative_quantity_and_price_are_errors():
    tables = small_tables()
    tables["sales"].loc[0, "quantity_sold"] = -2
    tables["sales"].loc[1, "unit_price"] = -1.0
    messages = errors_for(tables)
    assert any("quantity_sold" in m for m in messages)
    assert any("unit_price" in m for m in messages)


def test_duplicate_sale_is_an_error():
    tables = small_tables()
    tables["sales"].loc[1, "sale_date"] = "2026-01-02"
    assert any("duplicate" in m for m in errors_for(tables))


def test_duplicate_stock_row_is_an_error():
    tables = small_tables()
    tables["stock_log"].loc[1, "log_date"] = "2026-01-02"
    assert any("stock_log" in m and "duplicate" in m for m in errors_for(tables))


def test_unknown_product_is_an_error():
    tables = small_tables()
    tables["sales"].loc[0, "product_id"] = 99
    assert any("not in products" in m for m in errors_for(tables))


def test_future_sale_date_is_an_error():
    tables = small_tables()
    tables["sales"].loc[0, "sale_date"] = "2027-05-01"
    assert any("future" in m for m in errors_for(tables))


def test_bad_date_format_is_an_error():
    tables = small_tables()
    tables["sales"].loc[0, "sale_date"] = "02/01/2026"
    assert any("YYYY-MM-DD" in m for m in errors_for(tables))


def test_empty_cell_is_an_error():
    tables = small_tables()
    tables["sales"].loc[0, "quantity_sold"] = None
    assert any("empty cells" in m for m in errors_for(tables))


def test_missing_column_is_an_error():
    tables = small_tables()
    tables["sales"] = tables["sales"].drop(columns=["promo_flag"])
    assert any("missing columns" in m for m in errors_for(tables))


def test_stockout_flag_mismatch_is_only_a_warning():
    tables = small_tables()
    tables["stock_log"].loc[1, "is_stockout"] = 0
    errors, warnings = validate_raw(tables, today=TODAY)
    assert errors == []
    assert any("is_stockout" in m for m in warnings)


def test_open_order_arriving_in_the_future_is_allowed():
    tables = small_tables()
    tables["purchase_orders"].loc[0, "expected_date"] = "2027-02-01"
    assert errors_for(tables) == []


def test_received_order_needs_a_received_date():
    tables = small_tables()
    tables["purchase_orders"].loc[0, "status"] = "received"
    assert any("received_date" in m for m in errors_for(tables))


def test_missing_holiday_year_gives_a_warning():
    holidays = pd.DataFrame({"holiday_date": ["2026-02-05"], "holiday_name": ["Kashmir Day"]})
    warnings = check_holiday_years(holidays, "2025-01-01", "2026-12-25")
    assert len(warnings) == 1
    assert "2025" in warnings[0]
