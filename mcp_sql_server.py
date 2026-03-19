"""
mcp_sql_server.py
-----------------
MCP server that exposes a single tool: run_sql

This process is launched as a subprocess by orchestrator.py.
It communicates over stdin/stdout using the MCP JSON-RPC protocol.

CRITICAL: Never use print() in this file. All debug output must go to stderr
via the logger, because stdout is reserved for the MCP wire protocol.
"""

import json
import psycopg2
from mcp.server.fastmcp import FastMCP
import config
import logger

# ── Setup ─────────────────────────────────────────────────────────────────────
log = logger.get_logger("mcp_sql_server")

# Create the FastMCP server instance with a human-readable name
mcp = FastMCP("SQL Query Server")


# ── SQL Safety Validator ──────────────────────────────────────────────────────

def validate_sql_query(query: str) -> tuple[bool, str]:
    """
    Validate that a SQL query is safe to execute.
    Returns (is_valid: bool, error_message: str).
    If is_valid is True, error_message is an empty string.
    """
    # Remove leading/trailing whitespace
    cleaned_query = query.strip()

    if not cleaned_query:
        return False, "Query is empty."

    # Rule 1: Only SELECT statements are allowed.
    # Get the first word of the query (case-insensitive).
    first_word = cleaned_query.split()[0].upper()
    if first_word != "SELECT":
        return False, (
            f"Only SELECT queries are allowed. Got: '{first_word}'. "
            "INSERT, UPDATE, DELETE, CREATE, DROP, ALTER, TRUNCATE, MERGE are forbidden."
        )

    # Rule 2: Block multiple statements (semicolons allow stacking queries)
    if ";" in cleaned_query:
        return False, "Semicolons are not allowed. Only single SELECT statements are permitted."

    # Rule 3: Block SQL comments (can be used to hide malicious SQL)
    if "--" in cleaned_query or "/*" in cleaned_query:
        return False, "SQL comments (-- and /* */) are not allowed."

    # Rule 4: Check for forbidden keywords that could indicate write operations
    # even inside a SELECT (e.g. via stored procedures, CTEs with side effects)
    upper_query = cleaned_query.upper()
    forbidden_keywords = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE", "CREATE", "MERGE", "UPSERT"]
    for keyword in forbidden_keywords:
        # Check for keyword as a whole word (surrounded by spaces or at start/end)
        # We check with spaces to avoid false positives like "INSERTED_AT" column name
        # but also check at word boundaries by splitting
        words_in_query = upper_query.replace("(", " ").replace(")", " ").split()
        if keyword in words_in_query:
            return False, f"Forbidden keyword '{keyword}' found in query."

    return True, ""


def add_row_limit(query: str, max_rows: int) -> str:
    """
    Wrap the user query in an outer SELECT to enforce a hard row limit.
    This prevents the LLM from writing LIMIT 99999 to bypass safety.

    Example:
      Input:  SELECT * FROM employees
      Output: SELECT * FROM (SELECT * FROM employees) AS _safe_query LIMIT 100
    """
    # Remove trailing semicolon if present (already blocked by validator,
    # but defensive programming is good)
    clean_query = query.strip().rstrip(";")

    # Wrap in an outer query with LIMIT
    limited_query = f"SELECT * FROM ({clean_query}) AS _safe_query LIMIT {max_rows}"
    return limited_query


def execute_sql(query: str) -> str:
    """
    Execute a validated SQL query against PostgreSQL.
    Returns results as a JSON string (list of row objects).
    """
    connection = None
    try:
        # Open a fresh connection for each call (simple and safe for a POC)
        connection = psycopg2.connect(
            host=config.DB_HOST,
            port=config.DB_PORT,
            dbname=config.DB_NAME,
            user=config.DB_USER,
            password=config.DB_PASSWORD
        )

        cursor = connection.cursor()

        logger.log_debug(log, "Executing SQL", {"query": query})

        cursor.execute(query)

        # cursor.description is a list of Column objects; each has a .name attribute
        column_names = [column.name for column in cursor.description]

        # fetchall() returns a list of tuples; zip with column names to make dicts
        rows = cursor.fetchall()
        result_list = [dict(zip(column_names, row)) for row in rows]

        logger.log_debug(log, "SQL result", {"row_count": len(result_list), "rows": result_list})

        # Convert to JSON string; default=str handles datetime, Decimal, UUID etc.
        return json.dumps(result_list, indent=2, default=str)

    except psycopg2.Error as db_error:
        error_message = f"Database error: {db_error}"
        log.error(error_message)
        return json.dumps({"error": error_message})

    finally:
        # Always close the connection, even if an exception occurred
        if connection is not None:
            connection.close()


# ── MCP Tool Definition ───────────────────────────────────────────────────────

@mcp.tool()
def run_sql(query: str) -> str:
    """
    Execute a read-only SQL SELECT query against the employee database.
    Returns results as a JSON array of row objects.

    Rules:
    - Only SELECT statements are allowed
    - Results are automatically limited to 100 rows
    - No INSERT, UPDATE, DELETE, or schema changes are permitted

    Args:
        query: A SQL SELECT statement to execute

    Returns:
        JSON string containing an array of result rows, or an error message
    """
    log.info(f"Tool 'run_sql' called with query: {query}")

    # Step 1: Validate the query for safety
    is_valid, error_message = validate_sql_query(query)
    if not is_valid:
        log.warning(f"SQL validation failed: {error_message}")
        return json.dumps({"error": f"Query rejected: {error_message}"})

    # Step 2: Wrap the query with a hard row limit
    limited_query = add_row_limit(query, config.SQL_MAX_ROWS)
    log.info(f"Query after limit injection: {limited_query}")

    # Step 3: Execute the safe, limited query
    result = execute_sql(limited_query)
    return result


# ── Entry Point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # This log goes to stderr (safe), not stdout
    log.info("MCP SQL Server starting on stdio transport...")

    # Start the MCP server using stdio transport.
    # This reads JSON-RPC messages from stdin and writes responses to stdout.
    mcp.run(transport="stdio")
