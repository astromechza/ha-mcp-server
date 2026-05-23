"""FastMCP server exposing Home Assistant tools with allowlist enforcement."""

from __future__ import annotations

import json
import os
import re
import time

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
_allowlist_loaded_at: float = 0.0
_ALLOWLIST_TTL: float = 60.0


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
    """Return the shared AllowList, reloading from disk if older than _ALLOWLIST_TTL seconds."""
    global _allowlist, _allowlist_loaded_at
    if _allowlist is None or (time.monotonic() - _allowlist_loaded_at) > _ALLOWLIST_TTL:
        path = os.environ.get("HA_ALLOWLIST", "./allowlist.yaml")
        _allowlist = load_allowlist(path)
        _allowlist_loaded_at = time.monotonic()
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
async def call_ha_service(domain: str, service: str, service_data: str = "{}", return_response: bool = False) -> str:
    """Call a Home Assistant service and return the response as a JSON string.

    *domain* and *service* together must form an entry on the allowlist.
    If *service_data* contains an ``entity_id`` key (string or list), each
    entity must appear under ``entities.read_write`` in the allowlist.

    Set *return_response* to True only for services that return data (e.g.
    ``weather.get_forecasts``). Home Assistant returns 400 if this is True
    for services that do not support responses (e.g. ``light.turn_off``).

    Returns an error string instead of raising on failure.
    """
    try:
        check_service(_get_allowlist(), domain, service)
        data: dict = json.loads(service_data)
        raw_entity_id = data.get("entity_id")
        if raw_entity_id is not None:
            targets = (
                [raw_entity_id] if isinstance(raw_entity_id, str) else [str(t) for t in raw_entity_id]
            )
            for target in targets:
                check_entity_writable(_get_allowlist(), target)
        result = await _get_client().call_service(domain, service, data, return_response=return_response)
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


@mcp.tool()
async def list_ha_entities(domain: str = "") -> str:
    """Return allowed HA entities as a JSON array of {entity_id, state} objects.

    Calls Home Assistant /api/states, filters to entities permitted by the
    allowlist (read or read_write), and optionally restricts to a single domain
    (e.g. ``"light"``, ``"climate"``). Returns all allowed entities if domain
    is omitted.
    """
    try:
        states = await _get_client().get_all_states()
        al = _get_allowlist()
        result = []
        for s in states:
            eid = s["entity_id"]
            if domain and not eid.startswith(f"{domain}."):
                continue
            try:
                check_entity_readable(al, eid)
                result.append({"entity_id": eid, "state": s["state"]})
            except NotAllowedError:
                pass
        return json.dumps(result)
    except HAError as exc:
        return json.dumps({"error": "ha_error", "detail": str(exc)})
    except Exception as exc:
        return json.dumps({"error": "internal_error", "detail": str(exc)})


@mcp.tool()
async def list_ha_services(domain: str = "") -> str:
    """Return allowed HA services as a JSON array of {domain, service} objects.

    Calls Home Assistant /api/services, filters to services permitted by the
    allowlist, and optionally restricts to a single domain (e.g. ``"light"``).
    Returns all allowed services if domain is omitted.
    """
    try:
        raw = await _get_client().get_all_services()
        al = _get_allowlist()
        result = []
        for entry in raw:
            d = entry["domain"]
            if domain and d != domain:
                continue
            for svc in entry.get("services", {}):
                try:
                    check_service(al, d, svc)
                    result.append({"domain": d, "service": svc})
                except NotAllowedError:
                    pass
        return json.dumps(result)
    except HAError as exc:
        return json.dumps({"error": "ha_error", "detail": str(exc)})
    except Exception as exc:
        return json.dumps({"error": "internal_error", "detail": str(exc)})


@mcp.tool()
async def list_ha_areas() -> str:
    """Return all Home Assistant areas as a JSON array of {area_id, name, floor_id, floor_name} objects.

    Uses the HA Jinja2 template endpoint to enumerate the area registry.
    No allowlist filtering is applied — all configured areas are returned.
    floor_id and floor_name are null for areas not assigned to a floor.
    Note: area names reflect the physical layout of the home and are returned
    in full regardless of entity allowlist settings.
    """
    try:
        # HA Jinja2 sandbox doesn't support dict literals inside {{ }} comprehensions.
        # Use namespace + for loop — the idiomatic HA pattern for building lists.
        template = (
            "{% set ns = namespace(items=[]) %}"
            "{% for a in areas() %}"
            "{% set fid = namespace(val=none) %}"
            "{% for f in floors() %}{% if a in floor_areas(f) %}{% set fid.val = f %}{% endif %}{% endfor %}"
            "{% set ns.items = ns.items + [{'area_id': a, 'name': area_name(a), 'floor_id': fid.val, 'floor_name': floor_name(fid.val) if fid.val else none}] %}"
            "{% endfor %}"
            "{{ ns.items | tojson }}"
        )
        text = await _get_client()._render_template(template)
        return text
    except HAError as exc:
        return json.dumps({"error": "ha_error", "detail": str(exc)})
    except Exception as exc:
        return json.dumps({"error": "internal_error", "detail": str(exc)})


_SAFE_AREA_RE = re.compile(r'^[A-Za-z0-9_-]+$')


@mcp.tool()
async def list_ha_area_entities(area: str) -> str:
    """Return allowed entities in a Home Assistant area as a JSON array of {entity_id, state} objects.

    *area* must be an area ID (use ``list_ha_areas`` to discover IDs).
    Only entities permitted by the allowlist (read or read_write) are returned.
    Accepts alphanumeric characters, hyphens, and underscores only.
    """
    try:
        if not _SAFE_AREA_RE.match(area):
            return json.dumps({"error": "invalid_area", "detail": "area must match [A-Za-z0-9_-]+"})
        text = await _get_client()._render_template(
            f"{{{{ area_entities('{area}') | list | tojson }}}}"
        )
        entity_ids: list[str] = json.loads(text)
        al = _get_allowlist()
        result = []
        for eid in entity_ids:
            try:
                check_entity_readable(al, eid)
                result.append({"entity_id": eid})
            except NotAllowedError:
                pass
        return json.dumps(result)
    except json.JSONDecodeError as exc:
        return json.dumps({"error": "invalid_response", "detail": str(exc)})
    except HAError as exc:
        return json.dumps({"error": "ha_error", "detail": str(exc)})
    except Exception as exc:
        return json.dumps({"error": "internal_error", "detail": str(exc)})


def main() -> None:
    """Start the MCP server (blocking)."""
    mcp.run()


if __name__ == "__main__":
    main()
