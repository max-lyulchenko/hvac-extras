"""Fixtures of the HVAC Extras tests."""

import sys
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import pytest_socket

from custom_components.hvac_extras.const import (
    CONF_FAULT_DELAY,
    CONF_MIN_CYCLE,
    CONF_MODE,
    CONF_POWER_SENSOR,
    CONF_POWER_THRESHOLD,
    CONF_SENSOR_TIMEOUT,
    CONF_SWITCH,
    CONF_TARGET_STEP,
    CONF_TEMPERATURE_SENSOR,
    CONF_TOLERANCE,
    DOMAIN,
    MODE_HEAT,
)

SENSOR = "sensor.room_temperature"
SWITCH = "input_boolean.hvac"
POWER = "sensor.hvac_power"
CLIMATE = "climate.hvac"
PROBLEM = "binary_sensor.hvac_problem"

if sys.platform == "win32":
    # The Windows event loop wakes itself through a local TCP socket pair,
    # which the socket guard of the test plugin would block. CI runs on Linux
    # with the guard on.
    pytest_socket.disable_socket = lambda *args, **kwargs: None


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load the custom integration in every test."""


@pytest.fixture
def extra_options() -> dict[str, Any]:
    """Return options that a test overrides with parametrize."""
    return {}


@pytest.fixture
def options(extra_options: dict[str, Any]) -> dict[str, Any]:
    """Return the options of the entry."""
    return {
        "name": "HVAC",
        CONF_TEMPERATURE_SENSOR: SENSOR,
        CONF_SWITCH: SWITCH,
        CONF_POWER_SENSOR: POWER,
        CONF_MODE: MODE_HEAT,
        CONF_TOLERANCE: 0.5,
        CONF_MIN_CYCLE: {"seconds": 0},
        CONF_SENSOR_TIMEOUT: {"minutes": 30},
        CONF_POWER_THRESHOLD: 10.0,
        CONF_FAULT_DELAY: {"minutes": 2},
        CONF_TARGET_STEP: "0.5",
        **extra_options,
    }


@pytest.fixture
async def setup(hass: HomeAssistant, options: dict[str, Any]) -> MockConfigEntry:
    """Set up the switch, the sensors and the thermostat with the room at 20 °C."""
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(
        hass, "input_boolean", {"input_boolean": {"hvac": {}}}
    )
    hass.states.async_set(SENSOR, "20.0", {"unit_of_measurement": "°C"})
    hass.states.async_set(POWER, "0", {"unit_of_measurement": "W"})
    entry = MockConfigEntry(domain=DOMAIN, title="HVAC", options=options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
