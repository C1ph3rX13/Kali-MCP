# Kali-MCP
Kali MCP - Execute Kali Linux command asynchronously

## Use Case

On Kali

```bash
# install uv
curl -LsSf https://astral.sh/uv/install.sh | sh
# https://docs.astral.sh/uv/getting-started/installation/

# uv venv
uv venv -p 3.13 .venv
source .venv/bin/activate
uv init
uv add fastmcp loguru

# run
python3 agent.py
```

On client

```json
{
  "mcpServers": {
    "Kali-MCP": {
      "isActive": true,
      "name": "Kali MCP",
      "type": "streamableHttp",
      "description": "Kali MCP Server",
      "timeout": "6000",
      "baseUrl": "http://Kali IP:4000/mcp/   "
    }
  }
}
```
