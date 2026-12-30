import sqlite3
from pathlib import Path

from src import config

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


def db_path(database_url=None):
    url = database_url or config.DATABASE_URL
    if not url.startswith("sqlite:///"):
        raise ValueError("Only SQLite is supported for now. Use DATABASE_URL=sqlite:///inventory.db")
    path = Path(url[len("sqlite:///"):])
    if not path.is_absolute():
        path = config.ROOT_DIR / path
    return path


def connect(database_url=None):
    path = db_path(database_url)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn):
    conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
    conn.commit()
