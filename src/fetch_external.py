import json
from datetime import datetime, timedelta

import pandas as pd
import requests

from src import config

WEATHER_VARS = "temperature_2m_max,temperature_2m_min,precipitation_sum"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
HIJRI_TO_GREGORIAN_URL = "https://api.aladhan.com/v1/hToG/{date}"
HIJRI_METHOD = "UAQ"
TIMEOUT_SECONDS = 15
ARCHIVE_DELAY_DAYS = 7
WEATHER_COLUMNS = ["weather_date", "is_forecast", "temp_max", "temp_min", "rain_mm", "fetched_at"]


def ensure_cache_dir():
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    marker = config.CACHE_DIR / ".gitignore"
    if not marker.exists():
        marker.write_text("*\n", encoding="utf-8")  # keeps the saved copies out of Git
    return config.CACHE_DIR


def get_json(url, params, cache_name, offline=False, is_valid=None, fallback_pattern=None):
    """Ask the API and save a good answer. If that fails, use a saved copy.
    Returns (data, where) and where is 'api', 'cache' or None."""
    cache_dir = ensure_cache_dir()
    cache_path = cache_dir / cache_name

    if not offline:
        try:
            response = requests.get(url, params=params, timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
            data = response.json()
            if is_valid is not None and not is_valid(data):
                raise ValueError("unexpected reply")
            cache_path.write_text(json.dumps(data), encoding="utf-8")
            return data, "api"
        except (requests.RequestException, ValueError) as error:
            host = url.split("/")[2]
            print(f"  could not use {host} ({error.__class__.__name__}), trying a saved copy")

    candidates = []
    if cache_path.exists():
        candidates.append(cache_path)
    elif fallback_pattern:
        candidates = sorted(cache_dir.glob(fallback_pattern), key=lambda p: p.stat().st_mtime, reverse=True)
    for path in candidates:
        try:
            return json.loads(path.read_text(encoding="utf-8")), "cache"
        except ValueError:
            continue
    return None, None


def weather_reply_ok(data):
    return isinstance(data, dict) and isinstance(data.get("daily"), dict) and "time" in data["daily"]


def daily_to_frame(data):
    daily = data["daily"]
    return pd.DataFrame({
        "weather_date": daily["time"],
        "temp_max": daily.get("temperature_2m_max", []),
        "temp_min": daily.get("temperature_2m_min", []),
        "rain_mm": daily.get("precipitation_sum", []),
    })


def get_weather(start, end, offline=False):
    """Daily weather for the shop location. Old days come from the archive, the last
    week and the coming week come from the forecast service (its past_days option)."""
    today = config.today_local()
    start_date = pd.Timestamp(start).date()
    archive_end = today - timedelta(days=ARCHIVE_DELAY_DAYS)
    lat, lon = config.SHOP_LATITUDE, config.SHOP_LONGITUDE
    place = {"latitude": lat, "longitude": lon}

    frames = []
    if start_date <= archive_end:
        params = dict(place, start_date=start_date.isoformat(), end_date=archive_end.isoformat(),
                      daily=WEATHER_VARS, timezone=config.TIMEZONE)
        data, where = get_json(
            ARCHIVE_URL, params, f"weather_archive_{lat}_{lon}_{start_date}_{archive_end}.json",
            offline, weather_reply_ok, f"weather_archive_{lat}_{lon}_{start_date}_*.json")
        if data:
            frames.append(daily_to_frame(data))
            print(f"  weather history: loaded from {where}")

    params = dict(place, daily=WEATHER_VARS, timezone=config.TIMEZONE,
                  past_days=ARCHIVE_DELAY_DAYS, forecast_days=7)
    data, where = get_json(FORECAST_URL, params, f"weather_forecast_{lat}_{lon}.json",
                           offline, weather_reply_ok)
    if data:
        frames.append(daily_to_frame(data))
        print(f"  weather forecast: loaded from {where}")

    if not frames:
        print("  WARNING: no weather data available (no internet and no saved copy)")
        return pd.DataFrame(columns=WEATHER_COLUMNS)

    weather = pd.concat(frames, ignore_index=True)
    weather = weather.drop_duplicates("weather_date", keep="first")
    weather = weather.sort_values("weather_date").reset_index(drop=True)
    # today is still a forecast, only finished days count as observed
    weather["is_forecast"] = [int(pd.Timestamp(d).date() >= today) for d in weather["weather_date"]]
    weather["fetched_at"] = config.now_text()
    return weather[WEATHER_COLUMNS]


def read_gregorian_date(data):
    try:
        return datetime.strptime(data["data"]["gregorian"]["date"], "%d-%m-%Y").date()
    except (KeyError, TypeError, ValueError):
        return None


def hijri_to_gregorian(day, month, year, offline=False):
    hijri_text = f"{day:02d}-{month:02d}-{year}"
    url = HIJRI_TO_GREGORIAN_URL.format(date=hijri_text)
    data, where = get_json(url, {"calendarMethod": HIJRI_METHOD}, f"hijri_{HIJRI_METHOD}_{hijri_text}.json",
                           offline, lambda d: read_gregorian_date(d) is not None)
    return read_gregorian_date(data) if data else None


def hijri_year_for(gregorian_year):
    return int((gregorian_year - 622) * 1.030684)


def read_fallback_events(reference_dir):
    table = pd.read_csv(reference_dir / "islamic_events_fallback.csv")
    return [
        (row.event_name, pd.Timestamp(row.start_date).date(), pd.Timestamp(row.end_date).date())
        for row in table.itertuples()
    ]


def get_islamic_events(reference_dir=None, offline=False):
    """Ramadan and the two Eids as (name, first_day, last_day).
    Returns (events, source). source is 'api' or 'csv' (approximate built-in dates)."""
    reference_dir = reference_dir or config.REFERENCE_DIR
    first_year = hijri_year_for(pd.Timestamp(config.DATA_START).year)
    last_year = hijri_year_for(config.calendar_end().year)

    events = []
    complete = True
    for year in range(first_year, last_year + 1):
        ramadan = hijri_to_gregorian(1, 9, year, offline)
        shawwal = hijri_to_gregorian(1, 10, year, offline)
        adha = hijri_to_gregorian(10, 12, year, offline)
        if not (ramadan and shawwal):
            complete = False
            break
        events.append(("Ramadan", ramadan, shawwal - timedelta(days=1)))
        events.append(("Eid ul Fitr", shawwal, shawwal + timedelta(days=2)))
        if adha:
            events.append(("Eid ul Adha", adha, adha + timedelta(days=2)))
        elif year != last_year:
            complete = False  # the last year's Eid ul Adha is after the calendar window, so it may be missing
            break

    if complete:
        print("  Ramadan and Eid dates: loaded from the Aladhan API (or its saved copy)")
        return events, "api"

    print("  WARNING: Aladhan not available, using approximate dates from islamic_events_fallback.csv")
    return read_fallback_events(reference_dir), "csv"
