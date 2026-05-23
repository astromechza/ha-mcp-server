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
