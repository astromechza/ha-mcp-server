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
