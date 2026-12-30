import json
import shutil
from datetime import date

import pandas as pd
import pytest
import requests

from src import build_data, config, db, fetch_external
from src.build_data import build
from src.load_data import load_all, read_raw_tables

HIJRI_DATES = {
    "01-09-1446": "01-03-2025", "01-10-1446": "30-03-2025", "10-12-1446": "06-06-2025",
    "01-09-1447": "19-02-2026", "01-10-1447": "21-03-2026",
}  # Eid ul Adha 1447 is left out on purpose: the last year may be missing


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    reference = tmp_path / "reference"
    reference.mkdir()
    for name in ("islamic_events_fallback.csv", "manual_calendar.csv"):
        shutil.copy(config.REFERENCE_DIR / name, reference / name)
    holidays = tmp_path / "pk_holidays.csv"
    shutil.copy(config.HOLIDAYS_FILE, holidays)

    monkeypatch.setattr(config, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(config, "DATA_START", "2025-10-01")
    monkeypatch.setattr(config, "DATA_END", "2026-04-30")
    monkeypatch.setattr(config, "RANDOM_SEED", 42)
    return {
        "cache": tmp_path / "cache", "reference": reference, "holidays": holidays,
        "raw": tmp_path / "raw", "url": "sqlite:///" + str(tmp_path / "test.db"),
    }


def run(workspace, offline=True, regenerate=False):
    return build(offline=offline, regenerate=regenerate, database_url=workspace["url"],
                 raw_dir=workspace["raw"], reference_dir=workspace["reference"],
                 holidays_file=workspace["holidays"])


def query(workspace, sql):
    conn = db.connect(workspace["url"])
    rows = conn.execute(sql).fetchall()
    conn.close()
    return rows


def count(workspace, table):
    return query(workspace, f"SELECT COUNT(*) FROM {table}")[0][0]


def save_fake_cache(cache):
    cache.mkdir(parents=True, exist_ok=True)
    weather = {"daily": {"time": ["2025-10-01", "2025-10-02"],
                         "temperature_2m_max": [34.5, 35.0],
                         "temperature_2m_min": [22.0, 23.0],
                         "precipitation_sum": [0.0, 1.2]}}
    # saved on an older day: the end date in the name differs from today's, which must still work
    name = f"weather_archive_{config.SHOP_LATITUDE}_{config.SHOP_LONGITUDE}_{config.DATA_START}_2000-01-01.json"
    (cache / name).write_text(json.dumps(weather), encoding="utf-8")
    for hijri, gregorian in HIJRI_DATES.items():
        data = {"data": {"gregorian": {"date": gregorian}}}
        (cache / f"hijri_UAQ_{hijri}.json").write_text(json.dumps(data), encoding="utf-8")


def test_offline_build_without_any_saved_copy_works(workspace):
    assert run(workspace) == 0
    assert count(workspace, "products") == 40
    assert count(workspace, "sales") > 0
    assert count(workspace, "weather_daily") == 0
    expected_days = (config.calendar_end() - date(2025, 10, 1)).days + 1
    assert count(workspace, "calendar_days") == expected_days
    assert query(workspace, "SELECT DISTINCT source FROM calendar_days WHERE is_public_holiday = 0 "
                            "AND is_ramadan = 0") == [("csv",)]


def test_running_twice_gives_the_same_counts_and_logs_both_runs(workspace):
    save_fake_cache(workspace["cache"])
    run(workspace)
    tables = ("products", "sales", "stock_log", "purchase_orders", "calendar_days", "weather_daily")
    first = {t: count(workspace, t) for t in tables}
    run(workspace)
    assert first == {t: count(workspace, t) for t in tables}
    assert query(workspace, "SELECT status FROM pipeline_runs ORDER BY run_id") == [("success",), ("success",)]


def test_saved_copies_are_used_when_offline(workspace):
    save_fake_cache(workspace["cache"])
    assert run(workspace, offline=True) == 0
    assert count(workspace, "weather_daily") == 2
    assert query(workspace, "SELECT is_ramadan, source FROM calendar_days WHERE calendar_date = '2026-02-20'") == [(1, "api")]
    assert query(workspace, "SELECT is_eid, is_public_holiday FROM calendar_days WHERE calendar_date = '2026-03-21'") == [(1, 1)]
    assert query(workspace, "SELECT is_ramadan FROM calendar_days WHERE calendar_date = '2025-03-05'") == []  # before the data period


def test_eid_and_public_holiday_on_the_same_day_keep_both_names(workspace):
    save_fake_cache(workspace["cache"])
    run(workspace)
    rows = query(workspace, "SELECT holiday_name, source FROM calendar_days WHERE calendar_date = '2026-03-23'")
    assert rows == [("Eid ul Fitr / Pakistan Day", "csv")]


def test_manual_entry_can_remove_an_eid_day_completely(workspace):
    save_fake_cache(workspace["cache"])
    (workspace["reference"] / "manual_calendar.csv").write_text(
        "calendar_date,is_ramadan,is_eid,note\n2026-03-21,,0,moon not sighted\n", encoding="utf-8")
    run(workspace)
    rows = query(workspace, "SELECT is_eid, is_public_holiday, holiday_name, source FROM calendar_days "
                            "WHERE calendar_date = '2026-03-21'")
    assert rows == [(0, 0, None, "manual")]


def test_manual_entry_can_add_an_eid_day_and_blank_cells_keep_api_values(workspace):
    save_fake_cache(workspace["cache"])
    (workspace["reference"] / "manual_calendar.csv").write_text(
        "calendar_date,is_ramadan,is_eid,note\n2026-03-24,,1,sighted late\n"
        "2026-02-20,,,only a note\n", encoding="utf-8")
    run(workspace)
    added = query(workspace, "SELECT is_eid, is_public_holiday, holiday_name FROM calendar_days WHERE calendar_date = '2026-03-24'")
    assert added == [(1, 1, "Eid")]
    kept = query(workspace, "SELECT is_ramadan, source FROM calendar_days WHERE calendar_date = '2026-02-20'")
    assert kept == [(1, "manual")]


def test_failed_request_falls_back_to_saved_copy(workspace, monkeypatch):
    save_fake_cache(workspace["cache"])

    def no_internet(*args, **kwargs):
        raise requests.ConnectionError("no internet")

    monkeypatch.setattr(fetch_external.requests, "get", no_internet)
    weather = fetch_external.get_weather("2025-10-01", "2025-10-02", offline=False)
    assert weather["temp_max"].tolist() == [34.5, 35.0]


def test_a_bad_reply_is_not_saved_over_a_good_copy(workspace, monkeypatch):
    save_fake_cache(workspace["cache"])
    cache_file = workspace["cache"] / "hijri_UAQ_01-09-1446.json"
    before = cache_file.read_text(encoding="utf-8")

    class BadReply:
        def raise_for_status(self):
            pass

        def json(self):
            return {"code": 400, "status": "error"}

    monkeypatch.setattr(fetch_external.requests, "get", lambda *a, **k: BadReply())
    day = fetch_external.hijri_to_gregorian(1, 9, 1446, offline=False)
    assert day == date(2025, 3, 1)
    assert cache_file.read_text(encoding="utf-8") == before


def test_cache_folder_ignores_itself_in_git(workspace):
    save_fake_cache(workspace["cache"])
    run(workspace)
    assert (workspace["cache"] / ".gitignore").read_text(encoding="utf-8").strip() == "*"


def test_bad_data_stops_the_run_and_keeps_old_rows(workspace):
    run(workspace)
    before = count(workspace, "sales")
    sales = pd.read_csv(workspace["raw"] / "sales.csv")
    sales.loc[0, "quantity_sold"] = -5
    sales.to_csv(workspace["raw"] / "sales.csv", index=False)
    assert run(workspace) == 1
    assert count(workspace, "sales") == before
    assert query(workspace, "SELECT status FROM pipeline_runs ORDER BY run_id DESC LIMIT 1") == [("failed",)]


def test_a_failed_load_changes_nothing(workspace):
    run(workspace)
    before = count(workspace, "sales")
    tables = read_raw_tables(workspace["raw"])
    tables["products"] = tables["products"].iloc[1:]  # sales still point to the removed product
    conn = db.connect(workspace["url"])
    with pytest.raises(Exception):
        load_all(conn, tables, pd.DataFrame(columns=["calendar_date"]), pd.DataFrame())
    conn.close()
    assert count(workspace, "sales") == before
    assert count(workspace, "products") == 40


def test_changed_settings_regenerate_the_files(workspace, monkeypatch):
    run(workspace)
    first = pd.read_csv(workspace["raw"] / "sales.csv")
    monkeypatch.setattr(config, "RANDOM_SEED", 7)
    assert run(workspace) == 0
    second = pd.read_csv(workspace["raw"] / "sales.csv")
    assert not first.equals(second)


def test_unchanged_settings_keep_the_files(workspace):
    run(workspace)
    first = (workspace["raw"] / "sales.csv").stat().st_mtime_ns
    run(workspace)
    assert (workspace["raw"] / "sales.csv").stat().st_mtime_ns == first


def test_a_crash_is_logged_as_failed(workspace, monkeypatch):
    def crash(*args, **kwargs):
        raise RuntimeError("something broke")

    monkeypatch.setattr(build_data, "prepare_raw_data", crash)
    assert run(workspace) == 1
    assert query(workspace, "SELECT status FROM pipeline_runs") == [("failed",)]
