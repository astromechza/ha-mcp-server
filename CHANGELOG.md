# Changelog

## [0.3.4] - 2026-05-24

### Added

- `list_ha_areas()` — returns all HA areas as `[{area_id, name, floor_id, floor_name}]` via `/api/template`; floor fields are null for unassigned areas; no allowlist filtering (area topology is metadata)
- `list_ha_area_entities(area)` — returns allowlisted entities in an area; area ID validated against `[A-Za-z0-9_-]+` to prevent template injection
- `call_ha_service` now accepts `return_response` boolean (default `false`) — set `true` only for services that return data (e.g. `weather.get_forecasts`); HA returns 400 if set for non-response services

### Fixed

- `call_ha_service` no longer sends `?return_response=true` unconditionally — this caused HA to return 400 for all non-response services (e.g. `light.turn_off`, `climate.set_temperature`)

### Security

- `_render_template` is private on `HAClient` with an explicit warning against direct MCP exposure
- Template error responses (HTTP 200 with `"Template render error: ..."` body) now raised as `HAError` instead of silently returning unparseable text
- 10 s timeout on template requests

## [0.3.3] - 2026-05-23

### Fixed

- `call_ha_service` now passes `?return_response=true` to HA — response-capable services like `weather.get_forecasts` no longer return 400

## [0.3.2] - 2026-05-23

### Changed

- Allowlist reloads from disk automatically every 60 seconds — no restart needed after editing the config file

## [0.3.1] - 2026-05-23

### Added

- `list_ha_entities(domain?)` — queries HA `/api/states`, returns `[{entity_id, state}]` filtered to allowlist
- `list_ha_services(domain?)` — queries HA `/api/services`, returns `[{domain, service}]` filtered to allowlist
- Both tools accept optional `domain` parameter to restrict results (e.g. `"light"`)

## [0.3.0] - 2026-05-21

### Changed

- Entity allowlist now requires `read` / `read_write` sub-keys under `entities` — flat list format removed (no backward compat)
- `read` entities: `get_entity_state` only
- `read_write` entities: `get_entity_state` + allowed as `entity_id` targets in `call_ha_service`
- `list_allowed_entities` now returns `{"read": [...], "read_write": [...]}` instead of a flat array

## [0.2.0] - 2026-05-20

### Added

- fnmatch-style wildcard support in allowlist entries for both `entities` and `services`
- Patterns like `light.*` or `light.bedroom*` now match multiple IDs without listing each one
- Wildcards work inline with exact entries — no format change required

## [0.1.0] - Initial release

- FastMCP server exposing Home Assistant entities and services via MCP
- Allowlist-gated access: exact entity and service IDs only
- `get_entity_state`, `call_ha_service`, `list_allowed_entities`, `list_allowed_services` tools
