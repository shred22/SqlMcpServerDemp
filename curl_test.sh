#!/bin/bash
# ============================================================
# curl_test.sh
# Two raw curl calls showing the full tool-use conversation.
#
# TURN 1: User asks a question  →  Claude responds with tool_use
# TURN 2: We send dummy SQL rows →  Claude gives final answer
#
# NOTE: tool_use_id in Turn 2 is hardcoded to "tool_abc123".
#       Copy the real id from Turn 1 response and paste it below
#       if you want to chain the two calls exactly.
# ============================================================

ANTHROPIC_API_KEY="sk-ant-xxxxyourkeyherexxx"
API_URL="https://api.anthropic.com/v1/messages"
MODEL="claude-haiku-4-5-20251001"

# ===========================================================
# TURN 1 — User question → Claude generates SQL tool call
# ===========================================================
# What to look for in the response:
#   "stop_reason": "tool_use"
#   "content": [ { "type": "tool_use", "id": "...", "input": { "query": "SELECT ..." } } ]

curl --silent --request POST "$API_URL" \
  --header "x-api-key: $ANTHROPIC_API_KEY" \
  --header "anthropic-version: 2023-06-01" \
  --header "content-type: application/json" \
  --data '{
    "model": "'"$MODEL"'",
    "max_tokens": 1024,
    "system": "You are a helpful SQL assistant for an HR database.\n\nTABLE: employees\n  - id             SERIAL PRIMARY KEY\n  - first_name     VARCHAR(100)\n  - last_name      VARCHAR(100)\n  - date_of_joining DATE\n  - department     VARCHAR(100)\n  - level          VARCHAR(50)\n  - salary         NUMERIC(15,2)\n\nRULES:\n1. Only SELECT queries. Never INSERT, UPDATE, DELETE, DROP, etc.\n2. Always include LIMIT. Default LIMIT 100.\n3. No semicolons. No SQL comments.\n4. If user asks to modify data, say: Only read-only queries are allowed.",
    "tools": [
      {
        "name": "run_sql",
        "description": "Execute a read-only SQL SELECT query against the employees PostgreSQL database.",
        "input_schema": {
          "type": "object",
          "properties": {
            "query": {
              "type": "string",
              "description": "A read-only SQL SELECT query to execute."
            }
          },
          "required": ["query"]
        }
      }
    ],
    "messages": [
      {
        "role": "user",
        "content": "Show me all employees in Engineering department"
      }
    ]
  }' | jq


# ===========================================================
# TURN 2 — Send dummy SQL result → Claude gives final answer
# ===========================================================
# We replay the full conversation history:
#   message 1: original user question
#   message 2: assistant tool_use block (copy id from Turn 1 response)
#   message 3: user tool_result with fake DB rows
#
# What to look for in the response:
#   "stop_reason": "end_turn"
#   "content": [ { "type": "text", "text": "Here are the employees..." } ]
#
# IMPORTANT: Replace "tool_abc123" with the real id from Turn 1 response.

curl --silent --request POST "$API_URL" \
  --header "x-api-key: $ANTHROPIC_API_KEY" \
  --header "anthropic-version: 2023-06-01" \
  --header "content-type: application/json" \
  --data '{
    "model": "'"$MODEL"'",
    "max_tokens": 1024,
    "system": "You are a helpful SQL assistant for an HR database.\n\nTABLE: employees\n  - id, first_name, last_name, date_of_joining, department, level, salary\n\nRULES: Only SELECT. Always LIMIT. No semicolons.",
    "tools": [
      {
        "name": "run_sql",
        "description": "Execute a read-only SQL SELECT query against the employees PostgreSQL database.",
        "input_schema": {
          "type": "object",
          "properties": {
            "query": { "type": "string" }
          },
          "required": ["query"]
        }
      }
    ],
    "messages": [
      {
        "role": "user",
        "content": "Show me all employees in Engineering department"
      },
      {
        "role": "assistant",
        "content": [
          {
            "type": "tool_use",
            "id": "toolu_01JEdXVeLzpvXVSQTjyN1J9D",
            "name": "run_sql",
            "input": {
              "query": "SELECT * FROM employees WHERE department = '\''Engineering'\'' LIMIT 100"
            }
          }
        ]
      },
      {
        "role": "user",
        "content": [
          {
            "type": "tool_result",
            "tool_use_id": "toolu_01JEdXVeLzpvXVSQTjyN1J9D",
            "content": "[{\"id\": 1, \"first_name\": \"Alice\", \"last_name\": \"Sharma\", \"date_of_joining\": \"2023-03-15\", \"department\": \"Engineering\", \"level\": \"Senior\", \"salary\": 2500000.00}, {\"id\": 2, \"first_name\": \"Bob\", \"last_name\": \"Mehta\", \"date_of_joining\": \"2024-07-01\", \"department\": \"Engineering\", \"level\": \"Junior\", \"salary\": 1200000.00}]"
          }
        ]
      }
    ]
  }' | jq
