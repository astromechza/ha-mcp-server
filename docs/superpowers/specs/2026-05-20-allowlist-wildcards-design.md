# Allowlist Wildcard Support

**Date:** 2026-05-20  
**Status:** Approved

## Problem

The allowlist currently requires exact entity/service IDs. Users with many related entities (e.g. all lights) must list each one explicitly. `fnmatch`-style wildcards would allow concise patterns like `light.*` or `light.bedroom*`.

## Approach

Auto-detect wildcards inline: any entry containing `*`, `?`, or `[` is treated as an fnmatch pattern. No YAML format change — patterns live alongside exact entries in the same `entities` / `services` lists.

## Changes

### `src/ha_mcp/allowlist.py`

- `check_entity` and `check_service`: two-phase lookup
  1. Exact frozenset match (fast path — unchanged for non-wildcard configs)
  2. On miss, scan full list with `fnmatch.fnmatch(value, pattern)` — first match wins
- No new fields on `AllowList`; `_entity_set` / `_service_set` unchanged

### Tests

New cases covering:
- `light.*` matches `light.bedroom`, not `switch.fan`
- `light.bed*` matches `light.bedroom`, not `light.living_room`
- Wildcards work for services
- Exact entries work alongside patterns

### Docs

- `allowlist.example.yaml`: add a commented wildcard example
- `README.md`: document wildcard syntax in the allowlist format section

## Out of Scope

- Negation patterns (e.g. `!light.debug_*`)
- Regex support
- Performance optimisation (pre-splitting exact vs pattern lists) — allowlists are small
