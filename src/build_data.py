import argparse
import json
import subprocess
import traceback

import pandas as pd

from src import config, db
from src.fetch_external import ensure_cache_dir, get_islamic_events, get_weather
from src.generate_synthetic import generate, write_csvs
from src.load_data import (CORE_TABLES, build_calendar, load_all, read_holidays,
                           read_manual_calendar, read_raw_tables)
from src.validate_data import check_holiday_years, check_period, validate_database, validate_raw

META_FILE = "synthetic_meta.json"


def git_output(arguments):
    try:
        result = subprocess.run(["git"] + arguments, capture_output=True, text=True,
                                check=True, cwd=config.ROOT_DIR)
        return result.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def current_commit():
    return git_output(["rev-parse", "--short", "HEAD"]) or "unknown"


def working_tree_is_dirty():
    changes = git_output(["status", "--porcelain"])
    return bool(changes)


def start_run(conn):
    parameters = {"start": config.DATA_START, "end": config.DATA_END, "seed": config.RANDOM_SEED,
                  "git_dirty": working_tree_is_dirty()}
    cursor = conn.execute(
        "INSERT INTO pipeline_runs (triggered_by, started_at, status, code_commit, data_mode, parameters_json) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        ("manual", config.now_text(), "running", current_commit(), config.DATA_MODE, json.dumps(parameters)))
    conn.commit()
    return cursor.lastrowid


def finish_run(conn, run_id, status, metrics):
    conn.execute("UPDATE pipeline_runs SET finished_at = ?, status = ?, metrics_json = ? WHERE run_id = ?",
                 (config.now_text(), status, json.dumps(metrics), run_id))
    conn.commit()


def synthetic_settings(weather, events_source):
    """What the synthetic CSV files depend on. If this changes, the files are made again."""
    days = (pd.Timestamp(config.DATA_END) - pd.Timestamp(config.DATA_START)).days + 1
    in_period = weather[(weather["weather_date"] >= config.DATA_START) & (weather["weather_date"] <= config.DATA_END)]
    return {"start": config.DATA_START, "end": config.DATA_END, "seed": config.RANDOM_SEED,
            "full_weather": bool(len(in_period) >= 0.9 * days), "events_source": events_source}


def read_meta():
    path = ensure_cache_dir() / META_FILE
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None


def save_meta(settings):
    (ensure_cache_dir() / META_FILE).write_text(json.dumps(settings), encoding="utf-8")


def prepare_raw_data(raw_dir, weather, events, events_source, regenerate):
    """Makes the synthetic CSV files when needed. Returns the four tables."""
    if config.DATA_MODE == "real":
        print(f"  DATA_MODE is real, using the files in {raw_dir}")
        return read_raw_tables(raw_dir)

    settings = synthetic_settings(weather, events_source)
    missing = any(not (raw_dir / f"{name}.csv").exists() for name in CORE_TABLES)
    if regenerate:
        reason = "--regenerate was used"
    elif missing:
        reason = "the CSV files do not exist yet"
    elif read_meta() != settings:
        reason = "the settings or the weather and calendar data changed since the files were made"
    else:
        reason = None

    if reason:
        tables = generate(weather, events, config.DATA_START, config.DATA_END, config.RANDOM_SEED)
        write_csvs(tables, raw_dir)
        save_meta(settings)
        print(f"  generated synthetic data in {raw_dir} ({reason})")
    else:
        print(f"  synthetic files are up to date, using {raw_dir}")
    return read_raw_tables(raw_dir)


def run_steps(conn, run_id, offline, regenerate, raw_dir, reference_dir, holidays_file):
    print("1. Weather and calendar data")
    weather = get_weather(config.DATA_START, config.DATA_END, offline)
    events, events_source = get_islamic_events(reference_dir, offline)

    print("2. Shop data")
    tables = prepare_raw_data(raw_dir, weather, events, events_source, regenerate)

    print("3. Validation")
    holidays = read_holidays(holidays_file)
    errors, warnings = validate_raw(tables)
    warnings += check_holiday_years(holidays, config.DATA_START, config.DATA_END)
    if not errors:
        warnings += check_period(tables, config.DATA_START, config.DATA_END)
    for message in warnings:
        print("  warning:", message)
    if errors:
        for message in errors:
            print("  ERROR:", message)
        finish_run(conn, run_id, "failed", {"errors": errors})
        return 1
    print("  raw data checks passed")

    print("4. Loading into the database")
    calendar = build_calendar(events, events_source, holidays, read_manual_calendar(reference_dir),
                              config.DATA_START, config.calendar_end())
    load_all(conn, tables, calendar, weather)
    for message in validate_database(conn, config.DATA_START, config.DATA_END):
        print("  warning:", message)

    counts = {name: conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
              for name in CORE_TABLES + ["calendar_days", "weather_daily"]}
    counts["stockout_days"] = conn.execute("SELECT COUNT(*) FROM stock_log WHERE is_stockout = 1").fetchone()[0]
    finish_run(conn, run_id, "success", counts)

    print("Done. Rows in the database:")
    for name, number in counts.items():
        print(f"  {name}: {number}")
    return 0


def build(offline=False, regenerate=False, database_url=None, raw_dir=None,
          reference_dir=None, holidays_file=None):
    """Builds the whole database in one go. Returns 0 on success and 1 on failure."""
    raw_dir = raw_dir or config.RAW_DIR
    reference_dir = reference_dir or config.REFERENCE_DIR
    holidays_file = holidays_file or config.HOLIDAYS_FILE

    conn = db.connect(database_url)
    run_id = None
    try:
        db.init_db(conn)
        run_id = start_run(conn)
        print(f"Run {run_id} started (data mode: {config.DATA_MODE}, offline: {offline})")
        return run_steps(conn, run_id, offline, regenerate, raw_dir, reference_dir, holidays_file)
    except Exception as error:
        print(f"ERROR: the build stopped: {error.__class__.__name__}: {error}")
        traceback.print_exc()
        if run_id is not None:
            conn.rollback()
            finish_run(conn, run_id, "failed", {"error": f"{error.__class__.__name__}: {error}"})
        return 1
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="Build the inventory database")
    parser.add_argument("--offline", action="store_true", help="do not use the internet, use saved copies")
    parser.add_argument("--regenerate", action="store_true", help="create the synthetic CSV files again")
    args = parser.parse_args()
    raise SystemExit(build(offline=args.offline, regenerate=args.regenerate))


if __name__ == "__main__":
    main()
