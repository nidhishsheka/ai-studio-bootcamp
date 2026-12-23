# Day 19 — MCP server

| | Name | What |
|---|---|---|
| Tool | `search_manuals(query, k)` | Hybrid search over the 3 manuals (read-only) |
| Tool | `create_service_ticket(hospital, equipment, issue, priority)` | Asks the user to confirm (MCP elicitation), then creates the ticket |
| Resource | `manuals://list` | Manuals and their sections |
| Resource | `tickets://open` | Open + in-progress tickets |

```bash
python day19_mcp/mcp_agent.py --list                     # starts the server over stdio, lists tools, runs a search
python day19_mcp/mcp_agent.py "Ventilator O2 supply fail at City Care, what first? Raise a critical ticket."
npx @modelcontextprotocol/inspector .venv/bin/python day19_mcp/mcp_server/server.py   # click through in a browser
```

**Claude Desktop:** add this to `claude_desktop_config.json`, using absolute paths:
```json
{"mcpServers": {"amc-service-desk": {"command": "/Users/nidhish/ai-studio-bootcamp/.venv/bin/python",
  "args": ["/Users/nidhish/ai-studio-bootcamp/day19_mcp/mcp_server/server.py"]}}}
```

**Design choices**
- **Tools vs resources:** a tool is an action the model chooses to take, with arguments. A resource is read-only data the host attaches by URI. "Open tickets" is data, so it's a resource. "Create a ticket" changes something, so it's a tool.
- **Approval:** `create_service_ticket` uses an SDK *resolver* that asks the human before the tool body runs. This works on both protocol generations. A client that can't ask a human gets an error and nothing is created (fail closed).
- **One implementation, two front doors:** the tools reuse the Day 14 functions, so the LangGraph agent and any MCP host share the same, tested code.
- **Annotations:** `search_manuals` is marked read-only. Hosts can skip approval prompts for it, but should still prompt for the ticket tool.
