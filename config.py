import os
from dotenv import load_dotenv

load_dotenv()

API_ID = int(os.getenv("API_ID", 0))
API_HASH = os.getenv("API_HASH", "")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
LOGGER_ID = int(os.getenv("LOGGER_ID", 0))
MONGO_DB_URI = os.getenv("MONGO_DB_URI", "")
OWNER_ID = int(os.getenv("OWNER_ID", 0))
STRING_SESSION = os.getenv("STRING_SESSION", "")
ARTISTBOTS_API_URL = os.getenv("ARTISTBOTS_API_URL", "https://api.artistbotsapi.bond")
ARTISTBOTS_KEY = os.getenv("ARTISTBOTS_KEY", "")
