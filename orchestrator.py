"""
orchestrator.py
---------------
Main entry point for the MCP SQL POC.

This script:
1. Launches the MCP SQL server as a subprocess (via stdio)
2. Performs the MCP handshake and discovers available tools
3. Takes a user prompt (from command line or interactive input)
4. Runs a multi-turn conversation with the LLM
5. Prints the final answer

Flow:
  User Prompt
      │
      ▼
  Anthropic API ──► LLM decides to call run_sql tool
      │
      ▼
  MCP SQL Server ──► PostgreSQL ──► Returns rows as JSON
      │
      ▼
  Anthropic API ──► LLM interprets results
      │
      ▼
  Final Answer printed to console

Usage:
  python orchestrator.py
  python orchestrator.py "Show me all employees in Engineering"
"""

import sys
import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import anthropic_client
import config
import logger

# ── Setup ─────────────────────────────────────────────────────────────────────
log = logger.get_logger("orchestrator")


# ── Sample Prompts ─────────────────────────────────────────────────────────────
SAMPLE_PROMPTS = [
    "Show me all employees who joined in Q1 2026",
    "List employees in Engineering with salary greater than 20 LPA",
    "Who are the top 5 highest paid employees?",
    "How many employees are in each department?",
    "Show me all Senior level employees in the HR department",
]


# ── Main Async Function ───────────────────────────────────────────────────────

async def main():
    """
    Main entry point. Sets up the MCP connection and runs the conversation.
    """
    # ── Get the user prompt ──────────────────────────────────────────────────
    if len(sys.argv) > 1:
        # User passed a prompt as a command-line argument
        # Join all arguments in case the prompt has spaces and wasn't quoted
        user_prompt = " ".join(sys.argv[1:])
    else:
        # Interactive mode: show sample prompts and ask for input
        print("\n=== MCP SQL POC ===")
        print("\nSample prompts you can try:")
        for i, sample in enumerate(SAMPLE_PROMPTS, start=1):
            print(f"  {i}. {sample}")
        print()
        user_prompt = input("Enter your question (or press Enter to use sample #1): ").strip()
        if not user_prompt:
            user_prompt = SAMPLE_PROMPTS[0]

    print(f"\nUser: {user_prompt}")
    print("-" * 60)

    # ── Configure the MCP server subprocess ─────────────────────────────────
    # StdioServerParameters tells the MCP client how to launch the server.
    # The server process inherits environment variables via the SDK's
    # get_default_environment() which passes PATH, HOME, etc.
    # We pass env=None so the server also loads its own .env file.
    server_params = StdioServerParameters(
        command=sys.executable,          # use the same Python interpreter
        args=["mcp_sql_server.py"],      # script to run as the MCP server
        env=None                         # server loads its own .env file
    )

    log.info(f"Launching MCP server: {sys.executable} mcp_sql_server.py")

    # ── Connect to MCP server and run conversation ───────────────────────────
    # stdio_client() spawns the server process and creates async streams.
    # ClientSession manages the MCP protocol (initialize, list_tools, call_tool).
    # Both are async context managers that clean up on exit.
    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:

            # Step 1: Perform the MCP protocol handshake
            log.info("Performing MCP handshake (initialize)...")
            await session.initialize()
            log.info("MCP handshake complete.")

            # Step 2: Discover what tools the MCP server provides
            log.info("Fetching available tools from MCP server...")
            tools_result = await session.list_tools()
            available_tools = tools_result.tools

            if not available_tools:
                print("Error: MCP server reported no available tools. Exiting.")
                return

            log.info(f"Found {len(available_tools)} tool(s): {[t.name for t in available_tools]}")

            # Step 3: Run the multi-turn conversation
            # anthropic_client.run_conversation handles:
            #   - Sending the prompt to the LLM
            #   - Detecting tool calls in responses
            #   - Calling the MCP tools and feeding results back
            #   - Returning the final answer
            final_answer = await anthropic_client.run_conversation(
                user_prompt=user_prompt,
                mcp_tools=available_tools,
                session=session
            )

            # Step 4: Print the final answer
            print(f"\nAssistant:\n{final_answer}")
            print("-" * 60)


# ── Entry Point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # anyio.run() starts the async event loop and runs main()
    # This is the standard way to run async Python code
    anyio.run(main)
