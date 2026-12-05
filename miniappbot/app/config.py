import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
WEBAPP_URL = os.getenv("WEBAPP_URL", "").rstrip("/")  # https://... (Mini App uchun)
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "8524134316").replace(" ", "").split(",") if x}
DB_PATH = Path(os.getenv("DB_PATH", str(ROOT / "baza.xlsx")))
PORT = int(os.getenv("PORT", "8000"))
MEDIA_DIR = ROOT / "media"
