# ha-mcp

A [FastMCP](https://github.com/jlowin/fastmcp) server that exposes Home Assistant entities and services to AI assistants via the Model Context Protocol (MCP).

> **Alternative to the official integration:** Home Assistant ships a built-in [MCP Server integration](https://www.home-assistant.io/integrations/mcp_server/) that exposes all entities and services. This project is an intentional alternative for users who want an **external, allowlist-gated** server — useful when you want strict control over what an AI assistant can see and do, or when running the MCP server outside the Home Assistant process.

An **allowlist** gates every operation — the server rejects any entity or service not permitted by the config file before the request reaches Home Assistant.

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

Entities are split into two permission tiers:

- **`read`** — allowed for `get_entity_state` only (sensors, weather, read-only state)
- **`read_write`** — allowed for both `get_entity_state` and as targets in `call_ha_service`

```yaml
entities:
  read:
    - weather.forecast_home
    - sensor.*
  read_write:
    - light.*
    - climate.living_room

services:
  - light.turn_on
  - light.turn_off
  - climate.set_temperature
```

Service identifiers use the format `{domain}.{service}`.

### Wildcards

`fnmatch`-style wildcards are supported in all sections. `*` matches any sequence of characters; `?` matches a single character.

Exact entries and wildcard patterns can be mixed in the same list.

### Service entity targets

When `call_ha_service` is called with an `entity_id` in `service_data` (string or list), each entity is checked against the `read_write` list. Entities in `read` cannot be service targets.

## Security notes

- The server never exposes raw Home Assistant error responses to callers — only sanitized status descriptions.
- `HA_TOKEN` should be a dedicated, minimal-scope token. Do not use your main account token.
- Keep the allowlist as narrow as possible for your use case.
