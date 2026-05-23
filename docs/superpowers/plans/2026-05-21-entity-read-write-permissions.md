# Entity Read/Write Permissions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `read` / `read_write` permission tiers to allowlist entities, enforcing that read-only entities cannot be targeted in service calls.

**Architecture:** `AllowList` gains `read_entities` and `read_write_entities` fields replacing the old flat `entities` list. Two new check functions — `check_entity_readable` (either tier) and `check_entity_writable` (read_write only) — replace `check_entity`. `server.py` enforces write checks when `entity_id` appears in `call_ha_service` service_data. No backward compat with flat `entities` list.

**Tech Stack:** Python 3.11+, `fnmatch` (stdlib), `pytest`, `pyyaml`

---

### Task 1: Rewrite allowlist tests and implementation

**Files:**
- Modify: `tests/test_allowlist.py` (full replacement)
- Modify: `src/ha_mcp/allowlist.py` (full replacement)

- [ ] **Step 1: Replace tests/test_allowlist.py with failing tests**

Write this complete file (the old API no longer exists, so all tests will fail at import or runtime):

```python
import os
import tempfile

import pytest

from ha_mcp.allowlist import (
    AllowList,
    NotAllowedError,
    check_entity_readable,
    check_entity_writable,
    check_service,
    load_allowlist,
)


# ── check_entity_readable ──────────────────────────────────────────────────────

def test_read_entity_is_readable():
    al = AllowList(read_entities=["sensor.temp"])
    check_entity_readable(al, "sensor.temp")  # no exception


def test_read_write_entity_is_readable():
    al = AllowList(read_write_entities=["light.bedroom"])
    check_entity_readable(al, "light.bedroom")  # no exception


def test_unlisted_entity_not_readable():
    al = AllowList(read_entities=["sensor.temp"])
    with pytest.raises(NotAllowedError):
        check_entity_readable(al, "light.bedroom")


def test_read_entity_wildcard_readable():
    al = AllowList(read_entities=["sensor.*"])
    check_entity_readable(al, "sensor.outdoor_temp")  # no exception
    with pytest.raises(NotAllowedError):
        check_entity_readable(al, "light.bedroom")


def test_read_write_entity_wildcard_readable():
    al = AllowList(read_write_entities=["light.*"])
    check_entity_readable(al, "light.bedroom")  # no exception
    with pytest.raises(NotAllowedError):
        check_entity_readable(al, "switch.fan")


# ── check_entity_writable ─────────────────────────────────────────────────────

def test_read_write_entity_is_writable():
    al = AllowList(read_write_entities=["light.bedroom"])
    check_entity_writable(al, "light.bedroom")  # no exception


def test_read_only_entity_not_writable():
    al = AllowList(read_entities=["sensor.temp"])
    with pytest.raises(NotAllowedError):
        check_entity_writable(al, "sensor.temp")


def test_unlisted_entity_not_writable():
    al = AllowList()
    with pytest.raises(NotAllowedError):
        check_entity_writable(al, "light.bedroom")


def test_read_write_wildcard_writable():
    al = AllowList(read_write_entities=["light.*"])
    check_entity_writable(al, "light.kitchen")  # no exception
    with pytest.raises(NotAllowedError):
        check_entity_writable(al, "switch.fan")


# ── check_service ─────────────────────────────────────────────────────────────

def test_exact_service_allowed():
    al = AllowList(services=["light.turn_on"])
    check_service(al, "light", "turn_on")  # no exception


def test_exact_service_blocked():
    al = AllowList(services=["light.turn_on"])
    with pytest.raises(NotAllowedError):
        check_service(al, "switch", "toggle")


def test_wildcard_service_allowed():
    al = AllowList(services=["light.*"])
    check_service(al, "light", "turn_on")  # no exception
    check_service(al, "light", "turn_off")  # no exception
    with pytest.raises(NotAllowedError):
        check_service(al, "switch", "toggle")


def test_wildcard_service_prefix():
    al = AllowList(services=["light.turn_*"])
    check_service(al, "light", "turn_on")   # no exception
    check_service(al, "light", "turn_off")  # no exception
    with pytest.raises(NotAllowedError):
        check_service(al, "light", "toggle")


# ── load_allowlist ────────────────────────────────────────────────────────────

def _write_yaml(content: str) -> str:
    f = tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False)
    f.write(content)
    f.close()
    return f.name


def test_load_allowlist_full():
    path = _write_yaml("""
entities:
  read:
    - sensor.temp
  read_write:
    - light.bedroom
services:
  - light.turn_on
""")
    try:
        al = load_allowlist(path)
        assert al.read_entities == ["sensor.temp"]
        assert al.read_write_entities == ["light.bedroom"]
        assert al.services == ["light.turn_on"]
    finally:
        os.unlink(path)


def test_load_allowlist_missing_read_defaults_empty():
    path = _write_yaml("""
entities:
  read_write:
    - light.bedroom
""")
    try:
        al = load_allowlist(path)
        assert al.read_entities == []
        assert al.read_write_entities == ["light.bedroom"]
    finally:
        os.unlink(path)


def test_load_allowlist_missing_read_write_defaults_empty():
    path = _write_yaml("""
entities:
  read:
    - sensor.temp
""")
    try:
        al = load_allowlist(path)
        assert al.read_write_entities == []
    finally:
        os.unlink(path)


def test_load_allowlist_flat_entities_raises():
    path = _write_yaml("""
entities:
  - light.bedroom
""")
    try:
        with pytest.raises(ValueError, match="must be a mapping"):
            load_allowlist(path)
    finally:
        os.unlink(path)


def test_load_allowlist_empty_file():
    path = _write_yaml("")
    try:
        al = load_allowlist(path)
        assert al.read_entities == []
        assert al.read_write_entities == []
        assert al.services == []
    finally:
        os.unlink(path)


def test_load_allowlist_wildcards_preserved():
    path = _write_yaml("""
entities:
  read:
    - sensor.*
  read_write:
    - light.*
""")
    try:
        al = load_allowlist(path)
        assert al.read_entities == ["sensor.*"]
        assert al.read_write_entities == ["light.*"]
    finally:
        os.unlink(path)
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
uv run pytest tests/test_allowlist.py -v
```

Expected: failures due to `ImportError` (`check_entity_readable`, `check_entity_writable` not found) and `TypeError` (unexpected `read_entities` kwarg on `AllowList`).

- [ ] **Step 3: Replace src/ha_mcp/allowlist.py with new implementation**

Write this complete file:

```python
"""Allowlist loading and enforcement for Home Assistant MCP."""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass, field

import yaml


class NotAllowedError(Exception):
    """Signals that a requested entity or service is not on the allowlist."""


@dataclass
class AllowList:
    """Holds the sets of permitted entity IDs and service identifiers."""

    read_entities: list[str] = field(default_factory=list)
    read_write_entities: list[str] = field(default_factory=list)
    services: list[str] = field(default_factory=list)


def load_allowlist(path: str) -> AllowList:
    """Read and parse the YAML allowlist at *path*.

    The file must contain a top-level ``entities`` mapping with optional
    ``read`` and ``read_write`` lists, and an optional ``services`` list.

    Raises FileNotFoundError if *path* does not exist.
    Raises ValueError if the file cannot be parsed or has unexpected structure.
    """
    try:
        with open(path) as fh:
            raw = yaml.safe_load(fh)
    except yaml.YAMLError as exc:
        raise ValueError(f"Failed to parse allowlist at {path!r}: {exc}") from exc

    if raw is None:
        raw = {}

    if not isinstance(raw, dict):
        raise ValueError(
            f"Allowlist at {path!r} must be a YAML mapping, got {type(raw).__name__}"
        )

    entities_raw = raw.get("entities") or {}
    if not isinstance(entities_raw, dict):
        raise ValueError(
            "'entities' in allowlist must be a mapping with 'read' and/or 'read_write' keys"
        )

    read_entities = entities_raw.get("read") or []
    read_write_entities = entities_raw.get("read_write") or []
    services = raw.get("services") or []

    if not isinstance(read_entities, list):
        raise ValueError("'entities.read' in allowlist must be a list")
    if not isinstance(read_write_entities, list):
        raise ValueError("'entities.read_write' in allowlist must be a list")
    if not isinstance(services, list):
        raise ValueError("'services' in allowlist must be a list")

    return AllowList(
        read_entities=[str(e) for e in read_entities],
        read_write_entities=[str(e) for e in read_write_entities],
        services=[str(s) for s in services],
    )


def check_entity_readable(allowlist: AllowList, entity_id: str) -> None:
    """Raise NotAllowedError if *entity_id* is not in read or read_write."""
    all_readable = allowlist.read_entities + allowlist.read_write_entities
    if any(fnmatch.fnmatch(entity_id, pattern) for pattern in all_readable):
        return
    raise NotAllowedError(
        f"Entity {entity_id!r} is not on the allowlist. "
        "Add it under entities.read or entities.read_write."
    )


def check_entity_writable(allowlist: AllowList, entity_id: str) -> None:
    """Raise NotAllowedError if *entity_id* is not in read_write."""
    if any(fnmatch.fnmatch(entity_id, pattern) for pattern in allowlist.read_write_entities):
        return
    raise NotAllowedError(
        f"Entity {entity_id!r} is not permitted for write operations. "
        "Add it under entities.read_write."
    )


def check_service(allowlist: AllowList, domain: str, service: str) -> None:
    """Raise NotAllowedError if ``{domain}.{service}`` is not on the allowlist."""
    key = f"{domain}.{service}"
    if any(fnmatch.fnmatch(key, pattern) for pattern in allowlist.services):
        return
    raise NotAllowedError(
        f"Service {key!r} is not on the allowlist. "
        "Add it to the allowlist config to permit access."
    )
```

- [ ] **Step 4: Run tests to confirm all pass**

```bash
uv run pytest tests/test_allowlist.py -v
```

Expected: all 20 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/ha_mcp/allowlist.py tests/test_allowlist.py
git commit -m "feat: add read/read_write entity permission tiers to allowlist"
```

---

### Task 2: Update server.py

**Files:**
- Modify: `src/ha_mcp/server.py` (full replacement)

- [ ] **Step 1: Replace src/ha_mcp/server.py**

Write this complete file:

```python
"""FastMCP server exposing Home Assistant tools with allowlist enforcement."""

from __future__ import annotations

import json
import os

from fastmcp import FastMCP

from .allowlist import (
    AllowList,
    NotAllowedError,
    check_entity_readable,
    check_entity_writable,
    check_service,
    load_allowlist,
)
from .ha_client import HAClient, HAError

mcp = FastMCP("ha-mcp")

_client: HAClient | None = None
_allowlist: AllowList | None = None


def _get_client() -> HAClient:
    """Return the shared HAClient, creating it from environment variables on first call."""
    global _client
    if _client is None:
        url = os.environ.get("HA_URL")
        token = os.environ.get("HA_TOKEN")
        if not url:
            raise RuntimeError("HA_URL environment variable is not set.")
        if not token:
            raise RuntimeError("HA_TOKEN environment variable is not set.")
        _client = HAClient(base_url=url, token=token)
    return _client


def _get_allowlist() -> AllowList:
    """Return the shared AllowList, loading it from the config file on first call."""
    global _allowlist
    if _allowlist is None:
        path = os.environ.get("HA_ALLOWLIST", "./allowlist.yaml")
        _allowlist = load_allowlist(path)
    return _allowlist


@mcp.tool()
async def get_entity_state(entity_id: str) -> str:
    """Return the current state of a Home Assistant entity as a JSON string.

    *entity_id* must appear in the allowlist under ``entities.read`` or
    ``entities.read_write``. Returns an error string instead of raising on failure.
    """
    try:
        check_entity_readable(_get_allowlist(), entity_id)
        state = await _get_client().get_state(entity_id)
        return json.dumps(state)
    except NotAllowedError as exc:
        return json.dumps({"error": "not_allowed", "detail": str(exc)})
    except HAError as exc:
        return json.dumps({"error": "ha_error", "detail": str(exc)})
    except Exception as exc:
        return json.dumps({"error": "internal_error", "detail": str(exc)})


@mcp.tool()
async def call_ha_service(domain: str, service: str, service_data: str = "{}") -> str:
    """Call a Home Assistant service and return the response as a JSON string.

    *domain* and *service* together must form an entry on the allowlist.
    If *service_data* contains an ``entity_id`` key (string or list), each
    entity must appear under ``entities.read_write`` in the allowlist.

    Returns an error string instead of raising on failure.
    """
    try:
        check_service(_get_allowlist(), domain, service)
        data: dict = json.loads(service_data)
        raw_entity_id = data.get("entity_id")
        if raw_entity_id is not None:
            targets = (
                [raw_entity_id] if isinstance(raw_entity_id, str) else list(raw_entity_id)
            )
            for target in targets:
                check_entity_writable(_get_allowlist(), target)
        result = await _get_client().call_service(domain, service, data)
        return json.dumps(result)
    except json.JSONDecodeError as exc:
        return json.dumps({"error": "invalid_service_data", "detail": str(exc)})
    except NotAllowedError as exc:
        return json.dumps({"error": "not_allowed", "detail": str(exc)})
    except HAError as exc:
        return json.dumps({"error": "ha_error", "detail": str(exc)})
    except Exception as exc:
        return json.dumps({"error": "internal_error", "detail": str(exc)})


@mcp.tool()
async def list_allowed_entities() -> str:
    """Return a JSON object with 'read' and 'read_write' arrays of entity patterns."""
    try:
        al = _get_allowlist()
        return json.dumps({"read": al.read_entities, "read_write": al.read_write_entities})
    except Exception as exc:
        return json.dumps({"error": "internal_error", "detail": str(exc)})


@mcp.tool()
async def list_allowed_services() -> str:
    """Return a JSON array of every service identifier currently on the allowlist."""
    try:
        return json.dumps(_get_allowlist().services)
    except Exception as exc:
        return json.dumps({"error": "internal_error", "detail": str(exc)})


def main() -> None:
    """Start the MCP server (blocking)."""
    mcp.run()


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Run tests to confirm still passing**

```bash
uv run pytest tests/test_allowlist.py -v
```

Expected: all 20 tests PASS (server.py changes don't affect allowlist unit tests).

- [ ] **Step 3: Commit**

```bash
git add src/ha_mcp/server.py
git commit -m "feat: enforce read_write entity check in call_ha_service"
```

---

### Task 3: Update docs and version

**Files:**
- Modify: `allowlist.example.yaml`
- Modify: `README.md`
- Modify: `pyproject.toml`
- Modify: `CHANGELOG.md`

- [ ] **Step 1: Replace allowlist.example.yaml**

```yaml
# Home Assistant MCP – allowlist configuration
#
# Entities are split into two permission tiers:
#
#   read       – get_entity_state only (sensors, weather, read-only state)
#   read_write – get_entity_state AND can be targeted in call_ha_service
#
# fnmatch-style wildcards are supported: * matches any sequence of characters,
# ? matches a single character.
#
# Copy this file to allowlist.yaml (or the path set in HA_ALLOWLIST) and
# edit it to match your Home Assistant setup.

entities:
  read:
    - weather.forecast_home
    - sun.sun
    - sensor.*
  read_write:
    - light.*
    - switch.*
    - climate.living_room

services:
  - light.turn_on
  - light.turn_off
  - light.toggle
  - switch.turn_on
  - switch.turn_off
  - switch.toggle
  - climate.set_temperature
  - climate.set_hvac_mode
```

- [ ] **Step 2: Update README.md allowlist format section**

Find the `## Allowlist format` section and replace it entirely with:

```markdown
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
```

- [ ] **Step 3: Bump version in pyproject.toml**

Change `version = "0.2.0"` to `version = "0.3.0"`.

- [ ] **Step 4: Prepend to CHANGELOG.md**

Add this section above the existing `## [0.2.0]` entry:

```markdown
## [0.3.0] - 2026-05-21

### Changed

- Entity allowlist now requires `read` / `read_write` sub-keys under `entities` — flat list format removed (no backward compat)
- `read` entities: `get_entity_state` only
- `read_write` entities: `get_entity_state` + allowed as `entity_id` targets in `call_ha_service`
- `list_allowed_entities` now returns `{"read": [...], "read_write": [...]}` instead of a flat array
```

- [ ] **Step 5: Run tests one final time**

```bash
uv run pytest tests/test_allowlist.py -v
```

Expected: all 20 tests PASS.

- [ ] **Step 6: Commit**

```bash
git add allowlist.example.yaml README.md pyproject.toml CHANGELOG.md
git commit -m "chore: docs and version bump for 0.3.0 entity permission tiers"
```
