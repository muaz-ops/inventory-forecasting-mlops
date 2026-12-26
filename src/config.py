import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///inventory.db")
TIMEZONE = os.getenv("TIMEZONE", "Asia/Karachi")
DATA_MODE = os.getenv("DATA_MODE", "synthetic")
SHOP_LATITUDE = float(os.getenv("SHOP_LATITUDE", "31.5204"))
SHOP_LONGITUDE = float(os.getenv("SHOP_LONGITUDE", "74.3587"))

if DATA_MODE not in ("synthetic", "real"):
    raise ValueError("DATA_MODE must be synthetic or real")
