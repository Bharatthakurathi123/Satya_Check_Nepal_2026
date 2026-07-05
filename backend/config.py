from pathlib import Path

from dotenv import load_dotenv
import os


BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR.parent / "training" / "models"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
SECRET_KEY = os.getenv("SECRET_KEY") or "change-me-in-production"

# --- Database (SQLAlchemy) ---
# Point DATABASE_URL at your Postgres (default) or MySQL server. Examples:
#   postgresql+psycopg2://satyacheck:password@localhost:5432/satyacheck
#   mysql+pymysql://satyacheck:password@localhost:3306/satyacheck
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://satyacheck:satyacheck@localhost:5432/satyacheck",
)

# --- Auth / JWT ---
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

# Bootstrap admin: on startup, a user with this email is promoted to admin role
# (created with ADMIN_PASSWORD if it does not yet exist). Leave unset to skip.
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

MAX_CLAIM_LENGTH = 1000
MIN_CLAIM_LENGTH = 5

DUCKDUCKGO_RESULTS = 4
TOP_EVIDENCE_COUNT = 5

# Only the most snippet-relevant candidates get their full page fetched (we keep
# the top 5). Fetching ~10 instead of 30 is the single biggest retrieval speedup.
PAGE_FETCH_COUNT = 10

FETCH_TIMEOUT = 4
MAX_PAGE_CHARS = 800
