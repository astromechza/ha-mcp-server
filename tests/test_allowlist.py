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
