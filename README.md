# ha-mcp

A [FastMCP](https://github.com/jlowin/fastmcp) server that exposes Home Assistant entities and services to AI assistants via the Model Context Protocol (MCP).

An **allowlist** gates every operation — the server rejects any entity or service not explicitly listed in the config file before the request reaches Home Assistant.

## Tools

| Tool | Description |
|------|-------------|
| `get_entity_state` | Returns the current state of an allowed entity as JSON |
| `call_ha_service` | Calls an allowed Home Assistant service |
| `list_allowed_entities` | Lists all entity IDs on the allowlist |
| `list_allowed_services` | Lists all services on the allowlist |

## Setup

### 1. Install

```bash
uv pip install -e .
# or
pip install -e .
```

### 2. Configure the allowlist

Copy the example allowlist and edit it:

```bash
cp allowlist.example.yaml allowlist.yaml
```

Add the entity IDs and services you want to expose. Anything not listed is blocked.

### 3. Set environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `HA_URL` | Yes | Base URL of your Home Assistant instance (e.g. `http://homeassistant.local:8123`) |
| `HA_TOKEN` | Yes | Long-lived access token from your HA profile |
| `HA_ALLOWLIST` | No | Path to allowlist YAML file (default: `./allowlist.yaml`) |

```bash
export HA_URL="http://homeassistant.local:8123"
export HA_TOKEN="your-long-lived-token"
export HA_ALLOWLIST="./allowlist.yaml"
```

### 4. Run

```bash
ha-mcp
```

Or directly:

```bash
python -m ha_mcp.server
```

## Add to Claude Desktop / Claude Code

In your MCP config (e.g. `~/.claude/claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "ha-mcp": {
      "command": "ha-mcp",
      "env": {
        "HA_URL": "http://homeassistant.local:8123",
        "HA_TOKEN": "your-token-here",
        "HA_ALLOWLIST": "/path/to/allowlist.yaml"
      }
    }
  }
}
```

## Allowlist format

```yaml
entities:
  - light.living_room
  - switch.kitchen_fan

services:
  - light.turn_on
  - light.turn_off
  - switch.toggle
```

Service identifiers use the format `{domain}.{service}`.

## Security notes

- The server never exposes raw Home Assistant error responses to callers — only sanitized status descriptions.
- `HA_TOKEN` should be a dedicated, minimal-scope token. Do not use your main account token.
- Keep the allowlist as narrow as possible for your use case.
