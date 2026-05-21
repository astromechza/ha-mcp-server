# Changelog

## [0.2.0] - 2026-05-20

### Added

- fnmatch-style wildcard support in allowlist entries for both `entities` and `services`
- Patterns like `light.*` or `light.bedroom*` now match multiple IDs without listing each one
- Wildcards work inline with exact entries — no format change required

## [0.1.0] - Initial release

- FastMCP server exposing Home Assistant entities and services via MCP
- Allowlist-gated access: exact entity and service IDs only
- `get_entity_state`, `call_ha_service`, `list_allowed_entities`, `list_allowed_services` tools
