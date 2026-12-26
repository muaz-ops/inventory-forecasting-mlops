from src import config


def test_timezone_is_karachi():
    assert config.TIMEZONE == "Asia/Karachi"


def test_data_mode_is_valid():
    assert config.DATA_MODE in ("synthetic", "real")


def test_database_url_is_set():
    assert config.DATABASE_URL != ""
