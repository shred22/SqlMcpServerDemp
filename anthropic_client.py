"""
anthropic_client.py
-------------------
Handles all communication with the Anthropic API.

Responsibilities:
1. Build system prompt with the Employee table schema and SQL safety rules
2. Send user message with tool definitions
3. Detect tool_use blocks in the response
4. Support multi-turn: send tool results back, get final answer
5. Return the final text response to the orchestrator
"""

import anthropic
import config
import logger

# ── Setup ─────────────────────────────────────────────────────────────────────
log = logger.get_logger("anthropic_client")

# Initialize the Anthropic client (uses ANTHROPIC_API_KEY from environment)
client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)


# ── System Prompt ─────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """
You are a helpful SQL assistant for an HR database system.
You have access to the following PostgreSQL database schema:

TABLE: employees
  - id             SERIAL PRIMARY KEY
  - first_name     VARCHAR(100)    -- Employee's first name
  - last_name      VARCHAR(100)    -- Employee's last name
  - date_of_joining DATE           -- Date the employee joined the company
  - department     VARCHAR(100)    -- Department name (e.g. 'Engineering', 'Sales', 'HR')
  - level          VARCHAR(50)     -- Job level (e.g. 'Junior', 'Senior', 'Lead', 'Manager')
  - salary         NUMERIC(15, 2)  -- Annual salary in INR (e.g. 2500000.00 = 25 LPA)

IMPORTANT SQL RULES — YOU MUST FOLLOW THESE STRICTLY:

1. ONLY generate SELECT queries. Never generate INSERT, UPDATE, DELETE,
   CREATE, ALTER, DROP, TRUNCATE, MERGE, or UPSERT.

2. Always include a LIMIT clause. If the user does not specify a limit,
   use LIMIT 100.

3. Do NOT use SQL comments (-- or /* */).

4. Do NOT use semicolons at the end of queries.

5. If the user asks you to modify, delete, or insert data, respond with:
   "Only read-only queries are allowed."

6. Use standard PostgreSQL syntax.

7. For salary comparisons, note that "LPA" means "Lakhs Per Annum" in INR.
   1 LPA = 100,000 INR. So "20 LPA" = 2,000,000 in the salary column.

8. Q1 = January-March, Q2 = April-June, Q3 = July-September, Q4 = October-December.
   For date filtering, use EXTRACT(MONTH FROM date_of_joining) or date ranges.

When you receive a natural language question, translate it to a SQL query
and call the run_sql tool. Then interpret the results and give a clear,
human-readable answer.
""".strip()


# ── Multi-Turn Conversation Loop ──────────────────────────────────────────────

async def run_conversation(user_prompt: str, mcp_tools: list, session) -> str:
    """
    Run a complete conversation with the LLM, handling tool calls in a loop.

    Args:
        user_prompt: The natural language question from the user
        mcp_tools:   List of MCP Tool objects (from session.list_tools())
        session:     The active MCP ClientSession (used to call tools)

    Returns:
        The final text response from the LLM as a string
    """
    # Convert MCP Tool objects to the format Anthropic API expects
    anthropic_tools = convert_mcp_tools_to_anthropic_format(mcp_tools)

    logger.log_debug(log, "Anthropic tools schema", anthropic_tools)

    # Start the conversation with the user's message
    messages = [
        {"role": "user", "content": user_prompt}
    ]

    log.info(f"Starting conversation with prompt: {user_prompt}")

    # ── Multi-turn loop ──────────────────────────────────────────────────────
    # We keep calling the API until the model gives a final text response
    # (stop_reason == "end_turn"), with no more tool calls.

    final_response_text = ""
    max_turns = 5  # safety limit to prevent infinite loops

    for turn_number in range(1, max_turns + 1):
        log.info(f"Calling Anthropic API (turn {turn_number})...")

        # Build the request payload
        request_payload = {
            "model": config.ANTHROPIC_MODEL,
            "max_tokens": config.MAX_TOKENS,
            "system": SYSTEM_PROMPT,
            "tools": anthropic_tools,
            "messages": messages
        }

        logger.log_debug(log, f"API Request (turn {turn_number})", request_payload)

        # Call the Anthropic API
        response = client.messages.create(**request_payload)

        # Build a readable list of content blocks for debug logging
        content_blocks = []
        for block in response.content:
            if block.type == "text":
                content_blocks.append({"type": "text", "text": block.text})
            elif block.type == "tool_use":
                content_blocks.append({"type": "tool_use", "name": block.name, "input": block.input})

        logger.log_debug(log, f"API Response (turn {turn_number})", {
            "stop_reason": response.stop_reason,
            "content_blocks": content_blocks
        })

        log.info(f"Response stop_reason: {response.stop_reason}")

        # Add the assistant's response to the message history
        messages.append({"role": "assistant", "content": response.content})

        # ── Check if the model wants to call a tool ──────────────────────────
        if response.stop_reason == "tool_use":
            # Find all tool_use blocks in the response
            tool_use_blocks = [
                block for block in response.content
                if block.type == "tool_use"
            ]

            log.info(f"Model requested {len(tool_use_blocks)} tool call(s)")

            # Execute each tool call via MCP and collect results
            tool_results = []
            for tool_use_block in tool_use_blocks:
                tool_name  = tool_use_block.name
                tool_input = tool_use_block.input
                tool_id    = tool_use_block.id

                log.info(f"Calling MCP tool '{tool_name}' with input: {tool_input}")
                logger.log_debug(log, f"Tool call '{tool_name}'", tool_input)

                # Call the MCP server's tool (run_sql)
                mcp_result = await session.call_tool(tool_name, tool_input)

                # Extract text from MCP result content blocks
                result_text = extract_mcp_result_text(mcp_result)

                log.info(f"Tool '{tool_name}' returned result (first 200 chars): {result_text[:200]}")
                logger.log_debug(log, f"Tool result '{tool_name}'", result_text)

                # Format as a tool_result block for the Anthropic API
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_id,
                    "content": result_text
                })

            # Add all tool results as a user message and continue the loop
            messages.append({"role": "user", "content": tool_results})
            continue  # go back to the top of the loop to get the next response

        # ── Model gave a final text response ────────────────────────────────
        # stop_reason is "end_turn" — extract the text and exit the loop
        if response.stop_reason == "end_turn":
            for block in response.content:
                if block.type == "text":
                    final_response_text = block.text
                    break
            log.info("Conversation complete.")
            break

        # Unexpected stop_reason (e.g. "max_tokens")
        log.warning(f"Unexpected stop_reason: {response.stop_reason}")
        final_response_text = f"Conversation stopped unexpectedly: {response.stop_reason}"
        break

    else:
        # We hit the max_turns limit
        final_response_text = "Error: Maximum conversation turns reached without a final answer."
        log.error(final_response_text)

    return final_response_text


# ── Helper Functions ──────────────────────────────────────────────────────────

def convert_mcp_tools_to_anthropic_format(mcp_tools: list) -> list:
    """
    Convert MCP Tool objects to the format expected by the Anthropic API.

    MCP Tool has:
      - name:        str
      - description: str
      - inputSchema: dict (JSON Schema format)

    Anthropic expects:
      - name:         str
      - description:  str
      - input_schema: dict (JSON Schema format)
    """
    anthropic_format_tools = []
    for tool in mcp_tools:
        anthropic_tool = {
            "name":         tool.name,
            "description":  tool.description or "",
            "input_schema": tool.inputSchema  # MCP uses camelCase, Anthropic uses snake_case
        }
        anthropic_format_tools.append(anthropic_tool)
        log.info(f"Registered tool: '{tool.name}'")
    return anthropic_format_tools


def extract_mcp_result_text(mcp_result) -> str:
    """
    Extract plain text from an MCP CallToolResult object.

    MCP CallToolResult.content is a list of ContentBlock objects.
    Each block has a .type attribute; text blocks have a .text attribute.
    """
    text_parts = []
    for content_block in mcp_result.content:
        if hasattr(content_block, "text"):
            text_parts.append(content_block.text)
    return "\n".join(text_parts) if text_parts else "(empty result)"
