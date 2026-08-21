import os
from dotenv import load_dotenv

load_dotenv()

CRM_API_TOKEN = os.getenv("CRM_API_TOKEN", "bh_6tDidxadVb91v8MmFTj5Hg").strip()
CRM_BASE_URL = os.getenv(
    "CRM_BASE_URL",
    "https://analyst-assessment-production.up.railway.app/api/v1",
).rstrip("/")
WEBSITE_BASE_URL = os.getenv(
    "WEBSITE_BASE_URL",
    "https://analyst-assessment-production.up.railway.app",
).rstrip("/")

DB_PATH = os.getenv("DB_PATH", "review.db")

# Tune only after looking at your real sandbox.
CONFIDENT_MATCH_THRESHOLD = float(os.getenv("CONFIDENT_MATCH_THRESHOLD", "86"))
POSSIBLE_MATCH_THRESHOLD = float(os.getenv("POSSIBLE_MATCH_THRESHOLD", "68"))
DUPLICATE_MATCH_THRESHOLD = float(os.getenv("DUPLICATE_MATCH_THRESHOLD", "92"))

REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "20"))
