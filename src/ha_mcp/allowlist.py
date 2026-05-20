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
