# mcp-notes

Assistants cannot see your notes unless something hands them over safely; this MCP server exposes a folder of markdown notes (list, search, read, add, append) and nothing outside it.

## Run it
```
pip install -r requirements.txt
NOTES_DIR=./notes python -m mcp_notes     # stdio server, started by the client
claude mcp add notes -e NOTES_DIR=/path/to/notes -- python -m mcp_notes
```
Claude Desktop `claude_desktop_config.json` (use the full path to your Python and the project folder):
```
{"mcpServers": {"notes": {"command": "python", "args": ["-m", "mcp_notes"],
  "cwd": "/path/to/mcp-notes", "env": {"NOTES_DIR": "/path/to/notes"}}}}
```
Needs `mcp` below 2.0 (the code uses `mcp.server.fastmcp`). Tested with pytest, including a stdio session using the SDK client; not tested inside Claude Desktop or the Claude CLI. Note titles become filenames with only letters, digits, dash and underscore.
