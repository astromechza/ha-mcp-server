# Allowlist Wildcard Support Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add fnmatch-style wildcard matching to allowlist entity and service checks so entries like `light.*` or `light.bedroom*` match multiple IDs without format changes.

**Architecture:** Two-phase lookup in `check_entity` / `check_service`: exact frozenset match first (fast path), then `fnmatch.fnmatch` scan on miss. No YAML format change — wildcards live inline with exact entries.

**Tech Stack:** Python 3.11+, `fnmatch` (stdlib), `pytest`, `pyyaml`

---

### Task 1: Add pytest dev dependency and test scaffold

**Files:**
- Modify: `pyproject.toml`
- Create: `tests/__init__.py`
- Create: `tests/test_allowlist.py`

- [ ] **Step 1: Add pytest to pyproject.toml**

Add `[tool.hatch.envs.default]` section so `uv run pytest` works:

```toml
[tool.hatch.envs.default]
dependencies = [
    "pytest>=8.0",
]
```

The full `pyproject.toml` should look like:

```toml
[project]
name = "ha-mcp"
version = "0.1.0"
description = "FastMCP server for Home Assistant with allowlist enforcement"
requires-python = ">=3.11"
dependencies = [
    "fastmcp>=2.0",
    "httpx>=0.27",
    "pyyaml>=6.0",
]

[project.scripts]
ha-mcp = "ha_mcp.server:main"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/ha_mcp"]

[tool.hatch.envs.default]
dependencies = [
    "pytest>=8.0",
]
```

- [ ] **Step 2: Create empty tests package**

Create `tests/__init__.py` — empty file.

- [ ] **Step 3: Create test file with existing-behaviour tests**

Create `tests/test_allowlist.py`:

```python
import pytest
from ha_mcp.allowlist import AllowList, NotAllowedError, check_entity, check_service


def test_exact_entity_allowed():
    al = AllowList(entities=["light.living_room"])
    check_entity(al, "light.living_room")  # no exception


def test_exact_entity_blocked():
    al = AllowList(entities=["light.living_room"])
    with pytest.raises(NotAllowedError):
        check_entity(al, "light.kitchen")


def test_exact_service_allowed():
    al = AllowList(services=["light.turn_on"])
    check_service(al, "light", "turn_on")  # no exception


def test_exact_service_blocked():
    al = AllowList(services=["light.turn_on"])
    with pytest.raises(NotAllowedError):
        check_service(al, "switch", "toggle")
```

- [ ] **Step 4: Run tests to confirm they pass**

```bash
uv run pytest tests/test_allowlist.py -v
```

Expected: 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml tests/__init__.py tests/test_allowlist.py
git commit -m "chore: add pytest scaffold and baseline allowlist tests"
```

---

### Task 2: Write failing wildcard tests

**Files:**
- Modify: `tests/test_allowlist.py`

- [ ] **Step 1: Add wildcard test cases**

Append to `tests/test_allowlist.py`:

```python
def test_wildcard_entity_domain_star():
    al = AllowList(entities=["light.*"])
    check_entity(al, "light.bedroom")       # no exception
    check_entity(al, "light.living_room")   # no exception
    with pytest.raises(NotAllowedError):
        check_entity(al, "switch.fan")


def test_wildcard_entity_prefix():
    al = AllowList(entities=["light.bed*"])
    check_entity(al, "light.bedroom")       # no exception
    with pytest.raises(NotAllowedError):
        check_entity(al, "light.living_room")


def test_wildcard_entity_mixed_with_exact():
    al = AllowList(entities=["switch.fan", "light.*"])
    check_entity(al, "switch.fan")          # exact match
    check_entity(al, "light.kitchen")       # wildcard match
    with pytest.raises(NotAllowedError):
        check_entity(al, "climate.bedroom")


def test_wildcard_service_domain_star():
    al = AllowList(services=["light.*"])
    check_service(al, "light", "turn_on")   # no exception
    check_service(al, "light", "turn_off")  # no exception
    with pytest.raises(NotAllowedError):
        check_service(al, "switch", "toggle")


def test_wildcard_service_prefix():
    al = AllowList(services=["light.turn_*"])
    check_service(al, "light", "turn_on")   # no exception
    check_service(al, "light", "turn_off")  # no exception
    with pytest.raises(NotAllowedError):
        check_service(al, "light", "toggle")
```

- [ ] **Step 2: Run tests to confirm new ones fail**

```bash
uv run pytest tests/test_allowlist.py -v
```

Expected: 4 existing PASS, 5 new FAIL with `NotAllowedError` raised when it shouldn't be (wildcard not yet matched).

- [ ] **Step 3: Commit**

```bash
git add tests/test_allowlist.py
git commit -m "test: add failing wildcard allowlist tests"
```

---

### Task 3: Implement fnmatch wildcard support

**Files:**
- Modify: `src/ha_mcp/allowlist.py`

- [ ] **Step 1: Add fnmatch import and update check_entity**

Replace the current `check_entity` function in `src/ha_mcp/allowlist.py`:

```python
import fnmatch
```

Add at the top of the file alongside the existing imports (after `from __future__ import annotations`).

Replace `check_entity`:

```python
def check_entity(allowlist: AllowList, entity_id: str) -> None:
    """Raise NotAllowedError if *entity_id* is not on the allowlist."""
    if entity_id in allowlist._entity_set():
        return
    if any(fnmatch.fnmatch(entity_id, pattern) for pattern in allowlist.entities):
        return
    raise NotAllowedError(
        f"Entity {entity_id!r} is not on the allowlist. "
        "Add it to the allowlist config to permit access."
    )
```

Replace `check_service`:

```python
def check_service(allowlist: AllowList, domain: str, service: str) -> None:
    """Raise NotAllowedError if ``{domain}.{service}`` is not on the allowlist."""
    key = f"{domain}.{service}"
    if key in allowlist._service_set():
        return
    if any(fnmatch.fnmatch(key, pattern) for pattern in allowlist.services):
        return
    raise NotAllowedError(
        f"Service {key!r} is not on the allowlist. "
        "Add it to the allowlist config to permit access."
    )
```

The complete updated `src/ha_mcp/allowlist.py`:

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

    entities: list[str] = field(default_factory=list)
    services: list[str] = field(default_factory=list)

    def _entity_set(self) -> frozenset[str]:
        return frozenset(self.entities)

    def _service_set(self) -> frozenset[str]:
        return frozenset(self.services)


def load_allowlist(path: str) -> AllowList:
    """Read and parse the YAML allowlist at *path*.

    The file must contain top-level keys ``entities`` and/or ``services``,
    each holding a list of strings. Missing keys default to empty lists.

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

    entities = raw.get("entities") or []
    services = raw.get("services") or []

    if not isinstance(entities, list):
        raise ValueError("'entities' in allowlist must be a list")
    if not isinstance(services, list):
        raise ValueError("'services' in allowlist must be a list")

    return AllowList(entities=[str(e) for e in entities], services=[str(s) for s in services])


def check_entity(allowlist: AllowList, entity_id: str) -> None:
    """Raise NotAllowedError if *entity_id* is not on the allowlist."""
    if entity_id in allowlist._entity_set():
        return
    if any(fnmatch.fnmatch(entity_id, pattern) for pattern in allowlist.entities):
        return
    raise NotAllowedError(
        f"Entity {entity_id!r} is not on the allowlist. "
        "Add it to the allowlist config to permit access."
    )


def check_service(allowlist: AllowList, domain: str, service: str) -> None:
    """Raise NotAllowedError if ``{domain}.{service}`` is not on the allowlist."""
    key = f"{domain}.{service}"
    if key in allowlist._service_set():
        return
    if any(fnmatch.fnmatch(key, pattern) for pattern in allowlist.services):
        return
    raise NotAllowedError(
        f"Service {key!r} is not on the allowlist. "
        "Add it to the allowlist config to permit access."
    )
```

- [ ] **Step 2: Run all tests**

```bash
uv run pytest tests/test_allowlist.py -v
```

Expected: all 9 tests PASS.

- [ ] **Step 3: Commit**

```bash
git add src/ha_mcp/allowlist.py
git commit -m "feat: add fnmatch wildcard support to allowlist"
```

---

### Task 4: Update docs

**Files:**
- Modify: `allowlist.example.yaml`
- Modify: `README.md`

- [ ] **Step 1: Add wildcard examples to allowlist.example.yaml**

Replace the current contents of `allowlist.example.yaml`:

```yaml
# Home Assistant MCP – allowlist configuration
#
# List every entity ID and service the MCP server is permitted to access.
# Any request for an entity or service not listed here is rejected with an
# error before it reaches Home Assistant.
#
# Copy this file to allowlist.yaml (or the path set in HA_ALLOWLIST) and
# edit it to match your Home Assistant setup.
#
# fnmatch-style wildcards are supported: * matches any sequence of characters,
# ? matches a single character. Wildcards work in both entities and services.
# Examples:
#   light.*          – all light entities
#   light.bedroom*   – all entities starting with "light.bedroom"
#   switch.*         – all switches

entities:
  - light.living_room
  - light.kitchen
  - switch.kitchen_fan
  - climate.bedroom
  - sensor.outdoor_temperature
  - binary_sensor.front_door
  # Wildcard examples (uncomment to use):
  # - light.*
  # - sensor.temperature_*

services:
  - light.turn_on
  - light.turn_off
  - light.toggle
  - switch.turn_on
  - switch.turn_off
  - switch.toggle
  - climate.set_temperature
  - climate.set_hvac_mode
  # Wildcard examples (uncomment to use):
  # - light.*
  # - switch.*
```

- [ ] **Step 2: Update README allowlist format section**

Find the `## Allowlist format` section in `README.md` and replace it with:

```markdown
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

### Wildcards

`fnmatch`-style wildcards are supported in both `entities` and `services`. `*` matches any sequence of characters; `?` matches a single character.

```yaml
entities:
  - light.*          # all light entities
  - sensor.temp_*    # entities starting with "sensor.temp_"

services:
  - light.*          # all light services
```

Exact entries and wildcard patterns can be mixed in the same list.
```

- [ ] **Step 3: Run tests one final time**

```bash
uv run pytest tests/test_allowlist.py -v
```

Expected: all 9 tests PASS.

- [ ] **Step 4: Commit**

```bash
git add allowlist.example.yaml README.md
git commit -m "docs: document fnmatch wildcard support in allowlist"
```
