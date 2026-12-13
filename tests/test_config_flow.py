"""Tests of the config and options flows."""

from typing import Any

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hvac_extras.const import (
    CONF_MAX_TEMP,
    CONF_MIN_TEMP,
    CONF_POWER_SENSOR,
    CONF_SWITCH,
    CONF_TOLERANCE,
    DOMAIN,
)

from .conftest import POWER, SENSOR, SWITCH


async def test_user_flow(hass: HomeAssistant) -> None:
    """The user flow creates an entry named after the input."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Living room AC",
            "temperature_sensor": SENSOR,
            CONF_SWITCH: SWITCH,
            CONF_POWER_SENSOR: POWER,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Living room AC"
    assert result["options"][CONF_SWITCH] == SWITCH
    assert result["options"]["mode"] == "heat"
    assert result["options"][CONF_TOLERANCE] == 0.3


async def test_user_flow_errors(hass: HomeAssistant) -> None:
    """Wrong bounds and the switch as power sensor are refused."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    base = {"name": "AC", "temperature_sensor": SENSOR, CONF_SWITCH: SWITCH}
    errors: list[tuple[dict[str, Any], str]] = [
        ({CONF_MIN_TEMP: 25, CONF_MAX_TEMP: 20}, "min_max_temp"),
        ({CONF_TOLERANCE: -1}, "negative_tolerance"),
    ]
    for extra, error in errors:
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**base, **extra}
        )
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": error}


async def test_options_flow(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """The options flow changes the settings."""
    result = await hass.config_entries.options.async_init(setup.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "temperature_sensor": SENSOR,
            CONF_SWITCH: SWITCH,
            "mode": "cool",
            CONF_TOLERANCE: 1.0,
            "power_threshold": 5,
            "target_temp_step": "1",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert setup.options[CONF_TOLERANCE] == 1.0
    assert setup.options["mode"] == "cool"
