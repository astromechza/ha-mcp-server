# Entity Read/Write Permissions Design

**Date:** 2026-05-21
**Status:** Approved

## Problem

The allowlist currently treats all entities identically — any listed entity can be read or targeted in a service call. Users need finer control: some entities should be readable (sensor data, weather) but not writable (no service calls targeting them), while others need full read-write access.

## YAML Format

```yaml
entities:
  read:
    - weather.forecast_home
    - sun.sun
    - climate.*
  read_write:
    - climate.ben_office_radiator_thermostat_5
    - light.*

services:
  - climate.set_temperature
  - light.turn_on
  - light.turn_off
```

- Both `read` and `read_write` are optional (default empty list).
- `entities` must be a dict — flat list raises `ValueError` (no backward compat).
- fnmatch wildcards supported in both sections (carried over from 0.2.0).
- `services` format unchanged.

## `allowlist.py` Changes

`AllowList` dataclass replaces `entities: list[str]` with two fields:

```python
read_entities: list[str]        # readable only
read_write_entities: list[str]  # readable + writable
```

`load_allowlist` parses `entities.read` and `entities.read_write` from the YAML dict.

Two check functions replace `check_entity`:

- `check_entity_readable(allowlist, entity_id)` — fnmatch against `read_entities` OR `read_write_entities`
- `check_entity_writable(allowlist, entity_id)` — fnmatch against `read_write_entities` only

`check_entity` removed. `check_service` unchanged.

## `server.py` Changes

- `get_entity_state` → `check_entity_readable`
- `call_ha_service` → after service check, parse `service_data` JSON, extract `entity_id` key (may be `str` or `list[str]`), call `check_entity_writable` on each. If `entity_id` absent from service_data, no entity check.
- `list_allowed_entities` → returns `{"read": [...], "read_write": [...]}` instead of flat list.

## Error Messages

- `check_entity_readable` miss: `"Entity {id!r} is not on the allowlist. Add it under entities.read or entities.read_write."`
- `check_entity_writable` miss: `"Entity {id!r} is not permitted for write operations. Add it under entities.read_write."`

## Testing

Update existing tests + add:

- `read` entity allowed for `get_entity_state`
- `read` entity blocked for `call_ha_service` via `entity_id` in service_data
- `read_write` entity allowed for both
- `call_ha_service` with string `entity_id` in service_data
- `call_ha_service` with list `entity_id` in service_data
- `call_ha_service` with no `entity_id` in service_data (passes without entity check)
- Missing `entities.read` key defaults to empty
- Missing `entities.read_write` key defaults to empty
- Flat `entities` list raises `ValueError`
- Wildcards work in both `read` and `read_write`

## Docs

- Update `allowlist.example.yaml` to show new format
- Update `README.md` allowlist format section
- Bump version to `0.3.0`

## Out of Scope

- Multiple `entity_id` targets via `target:` field (HA newer API) — not supported
- `read_write` entities auto-populating service `entity_id` suggestions
