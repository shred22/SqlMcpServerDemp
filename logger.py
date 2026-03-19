"""
logger.py
---------
Shared logging utilities.

IMPORTANT: All output goes to STDERR.
The MCP server uses STDOUT for its JSON-RPC wire protocol.
Any print() or log to STDOUT in mcp_sql_server.py would break the protocol.
"""

import logging
import json
import sys


def get_logger(name: str) -> logging.Logger:
    """
    Return a named logger that writes to stderr.
    Calling this multiple times with the same name returns the same logger
    without duplicating handlers (Python's logging module is a singleton registry).
    """
    logger = logging.getLogger(name)

    # Only add a handler if one doesn't already exist (avoid duplicate output)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
            datefmt="%H:%M:%S"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)

    return logger


def log_debug(logger: logging.Logger, label: str, data: object):
    """
    Log a structured debug message if DEBUG_LOGGING is enabled.
    Uses json.dumps with default=str to handle non-serializable types
    like datetime, Decimal, and UUID that come from psycopg2.
    """
    # Import here to avoid circular imports at module load time
    import config
    if config.DEBUG_LOGGING:
        try:
            formatted = json.dumps(data, indent=2, default=str)
        except Exception:
            formatted = str(data)
        logger.debug(f"{label}:\n{formatted}")
