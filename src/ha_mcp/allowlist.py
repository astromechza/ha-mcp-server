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
