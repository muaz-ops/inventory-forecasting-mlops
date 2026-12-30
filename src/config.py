import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw"
REFERENCE_DIR = ROOT_DIR / "data" / "reference"
CACHE_DIR = ROOT_DIR / "data" / "cache"
HOLIDAYS_FILE = RAW_DIR / "pk_holidays.csv"

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///inventory.db")
TIMEZONE = os.getenv("TIMEZONE", "Asia/Karachi")
DATA_MODE = os.getenv("DATA_MODE", "synthetic")
SHOP_LATITUDE = float(os.getenv("SHOP_LATITUDE", "31.5204"))
SHOP_LONGITUDE = float(os.getenv("SHOP_LONGITUDE", "74.3587"))
DATA_START = os.getenv("DATA_START", "2025-01-01")
DATA_END = os.getenv("DATA_END", "2026-12-25")
RANDOM_SEED = int(os.getenv("RANDOM_SEED", "42"))
CALENDAR_EXTRA_DAYS = 90

if DATA_MODE not in ("synthetic", "real"):
    raise ValueError("DATA_MODE must be synthetic or real")


def now_local():
    return datetime.now(ZoneInfo(TIMEZONE))


def now_text():
    return now_local().strftime("%Y-%m-%d %H:%M:%S")


def today_local():
    return now_local().date()


def calendar_end():
    """The calendar table runs a bit past DATA_END so upcoming holidays are known."""
    end = datetime.strptime(DATA_END, "%Y-%m-%d").date()
    return end + timedelta(days=CALENDAR_EXTRA_DAYS)
