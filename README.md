# MCP SQL POC

A Python proof-of-concept demonstrating the **Model Context Protocol (MCP)** with Anthropic's Claude.
Ask natural language questions about an employee database — Claude generates SQL, executes it via MCP, and returns a human-readable answer.

---

## Architecture

```
User Prompt
    │
    ▼
orchestrator.py ──► Anthropic API (Claude)
                         │
                    tool_use detected
                         │
                         ▼
               mcp_sql_server.py (subprocess)
                         │
                    psycopg2
                         │
                         ▼
                    PostgreSQL
                         │
                    rows as JSON
                         │
                         ▼
               Anthropic API (Claude)
                         │
                    final answer
                         ▼
                    printed to console
```

**Two processes communicate over stdio (MCP JSON-RPC):**
- `orchestrator.py` — spawns the MCP server, calls Claude, handles the tool loop
- `mcp_sql_server.py` — subprocess; exposes `run_sql` tool; validates SQL safety; queries PostgreSQL

---

## Project Structure

```
SqlMcp/
├── orchestrator.py       # Entry point
├── anthropic_client.py   # Anthropic API + multi-turn conversation loop
├── mcp_sql_server.py     # MCP server — SQL tool with safety validation
├── config.py             # All config loaded from .env
├── logger.py             # Debug logging (stderr only)
├── setup_db.sql          # PostgreSQL schema + seed data
├── requirements.txt      # Python dependencies
└── .env.example          # Credential template — copy to .env
```

---

## Setup

### 1. Install dependencies with uv

```bash
# Install uv if you don't have it
curl -LsSf https://astral.sh/uv/install.sh | sh

# Create virtual environment and install dependencies
uv venv
source .venv/bin/activate      # Linux/macOS
# .venv\Scripts\activate       # Windows

uv pip install -r requirements.txt
```

### 2. Set up PostgreSQL

```bash
# Create the database
createdb -U postgres mcp_poc

# Create the employees table and insert sample data
psql -U postgres -d mcp_poc -f setup_db.sql
```

### 3. Configure environment variables

```bash
cp .env.example .env
# Edit .env — fill in ANTHROPIC_API_KEY and DB_PASSWORD
```

Minimum required values in `.env`:
```
ANTHROPIC_API_KEY=sk-ant-...
DB_NAME=mcp_poc
DB_USER=postgres
DB_PASSWORD=your_password
```

---

## Run

```bash
# Interactive mode (shows sample prompts)
uv run orchestrator.py

# Pass a prompt directly
uv run orchestrator.py "Show me all employees who joined in Q1 2026"
uv run orchestrator.py "List employees in Engineering with salary greater than 20 LPA"
uv run orchestrator.py "Who are the top 5 highest paid employees?"
uv run orchestrator.py "How many employees are in each department?"

# Enable debug logging (shows full API request/response payloads)
DEBUG_LOGGING=true uv run orchestrator.py "Show me all Senior engineers"
```

---

## Employee Table Schema

| Column           | Type           | Description                          |
|------------------|----------------|--------------------------------------|
| `id`             | SERIAL PK      | Auto-increment ID                    |
| `first_name`     | VARCHAR(100)   | First name                           |
| `last_name`      | VARCHAR(100)   | Last name                            |
| `date_of_joining`| DATE           | Join date                            |
| `department`     | VARCHAR(100)   | Department (Engineering, HR, etc.)   |
| `level`          | VARCHAR(50)    | Job level (Junior, Senior, Lead, ...) |
| `salary`         | NUMERIC(15,2)  | Annual salary in INR (1 LPA = 100,000)|

---

## SQL Safety Rules

The MCP server enforces these rules on every query:

- **SELECT only** — INSERT, UPDATE, DELETE, DROP, ALTER, etc. are rejected
- **No semicolons** — prevents statement stacking
- **No SQL comments** — prevents `--` and `/* */` injection
- **Hard row limit** — every query is wrapped with `LIMIT 100` regardless of what the LLM generates
- If the user asks for a write operation, Claude responds: *"Only read-only queries are allowed."*

---

## Extending

**Add a new table:** Add it to `setup_db.sql`, add its schema to `SYSTEM_PROMPT` in `anthropic_client.py`.

**Add a new tool:** Add a new `@mcp.tool()` function in `mcp_sql_server.py` — it is discovered automatically.

**Change the row limit:** Set `SQL_MAX_ROWS=50` in `.env`.
