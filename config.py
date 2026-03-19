"""
config.py
---------
Central configuration for the MCP SQL POC.
All values come from environment variables or a .env file.
Required variables raise an error immediately on startup if missing.
"""

import os
from dotenv import load_dotenv

# Load .env file from the current working directory (if it exists)
load_dotenv()

# ── Anthropic ────────────────────────────────────────────────────────────────
ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]          # required
ANTHROPIC_MODEL   = os.getenv("ANTHROPIC_MODEL", "claude-opus-4-5")
MAX_TOKENS        = int(os.getenv("MAX_TOKENS", "4096"))

# ── PostgreSQL ───────────────────────────────────────────────────────────────
DB_HOST     = os.getenv("DB_HOST", "localhost")
DB_PORT     = int(os.getenv("DB_PORT", "5432"))
DB_NAME     = os.environ["DB_NAME"]       # required
DB_USER     = os.environ["DB_USER"]       # required
DB_PASSWORD = os.environ["DB_PASSWORD"]   # required

# ── Safety ───────────────────────────────────────────────────────────────────
# Maximum rows the SQL tool is allowed to return
SQL_MAX_ROWS = int(os.getenv("SQL_MAX_ROWS", "100"))

# ── Logging ──────────────────────────────────────────────────────────────────
# Set DEBUG_LOGGING=true in .env to see full request/response payloads
DEBUG_LOGGING = os.getenv("DEBUG_LOGGING", "false").lower() == "true"
