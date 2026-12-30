from datetime import timedelta

import pandas as pd

from src import config

CORE_TABLES = ["products", "sales", "stock_log", "purchase_orders"]
# tables that depend on the core tables are cleared first
CLEAR_ORDER = ["alerts", "product_status", "forecasts", "purchase_orders",
               "stock_log", "sales", "products", "calendar_days", "weather_daily"]
CALENDAR_COLUMNS = ["calendar_date", "is_public_holiday", "holiday_name", "is_ramadan",
                    "is_eid", "hijri_date", "source", "updated_at"]
WEATHER_COLUMNS = ["weather_date", "is_forecast", "temp_max", "temp_min", "rain_mm", "fetched_at"]


def read_raw_tables(raw_dir):
    tables = {}
    for name in CORE_TABLES:
        path = raw_dir / f"{name}.csv"
        if not path.exists():
            raise FileNotFoundError(
                f"{path} not found. With DATA_MODE=synthetic run with --regenerate, "
                "with DATA_MODE=real put your CSV files in data/raw")
        tables[name] = pd.read_csv(path)
    return tables


def read_holidays(holidays_file):
    table = pd.read_csv(holidays_file)
    for column in ("holiday_date", "holiday_name"):
        if column not in table.columns:
            raise ValueError(f"{holidays_file} needs the columns holiday_date and holiday_name")
    return table


def read_manual_calendar(reference_dir):
    """Manual corrections. A blank cell means: keep the value from the API."""
    path = reference_dir / "manual_calendar.csv"
    if not path.exists():
        return {}
    table = pd.read_csv(path)
    corrections = {}
    for row in table.itertuples():
        try:
            key = pd.Timestamp(row.calendar_date).date().isoformat()
        except (ValueError, TypeError):
            print(f"  warning: manual_calendar.csv has a row with an invalid date: {row.calendar_date}")
            continue
        corrections[key] = (flag_or_none(row.is_ramadan), flag_or_none(row.is_eid))
    return corrections


def flag_or_none(value):
    if pd.isna(value) or str(value).strip() == "":
        return None
    return int(float(value))


def build_calendar(events, events_source, holidays, manual, start, end):
    """One row per day.
    Names: the Eid name and the public holiday name are joined when they fall on the same day.
    Source: manual first, then the holiday csv, then the events source (api or csv)."""
    holiday_names = dict(zip(holidays["holiday_date"], holidays["holiday_name"]))
    updated_at = config.now_text()

    rows = []
    day = pd.Timestamp(start).date()
    last = pd.Timestamp(end).date()
    while day <= last:
        key = day.isoformat()
        is_ramadan, is_eid, eid_name = 0, 0, None
        for event_name, first, final in events:
            if first <= day <= final:
                if event_name == "Ramadan":
                    is_ramadan = 1
                else:
                    is_eid, eid_name = 1, event_name

        source = events_source
        if key in holiday_names:
            source = "csv"
        if key in manual:
            ramadan_fix, eid_fix = manual[key]
            if ramadan_fix is not None:
                is_ramadan = ramadan_fix
            if eid_fix is not None:
                is_eid = eid_fix
                eid_name = (eid_name or "Eid") if eid_fix else None
            source = "manual"

        names = []
        if is_eid and eid_name:
            names.append(eid_name)
        if key in holiday_names and holiday_names[key] not in names:
            names.append(holiday_names[key])

        rows.append({
            "calendar_date": key, "is_public_holiday": int(len(names) > 0),
            "holiday_name": " / ".join(names) if names else None,
            "is_ramadan": is_ramadan, "is_eid": is_eid, "hijri_date": None,
            "source": source, "updated_at": updated_at,
        })
        day += timedelta(days=1)
    return pd.DataFrame(rows, columns=CALENDAR_COLUMNS)


def to_python(value):
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def insert_frame(conn, table, frame):
    columns = list(frame.columns)
    marks = ", ".join("?" for _ in columns)
    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})"
    rows = [tuple(to_python(v) for v in row) for row in frame.itertuples(index=False, name=None)]
    conn.executemany(sql, rows)


def load_all(conn, tables, calendar, weather):
    """Replaces the data tables in one transaction: either everything is loaded or nothing changes.
    The forecast, status and alert tables are cleared too, because they were made from the old data
    and the next pipeline run makes them again."""
    with conn:
        for name in CLEAR_ORDER:
            conn.execute(f"DELETE FROM {name}")
        for name in CORE_TABLES:
            insert_frame(conn, name, tables[name])
        insert_frame(conn, "calendar_days", calendar)
        if len(weather):
            insert_frame(conn, "weather_daily", weather[WEATHER_COLUMNS])
