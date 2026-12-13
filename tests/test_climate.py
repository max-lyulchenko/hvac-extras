"""Tests of the thermostat and the problem sensor."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.climate import (
    ATTR_HVAC_ACTION,
    ATTR_HVAC_MODE,
    DOMAIN as CLIMATE_DOMAIN,
    SERVICE_SET_HVAC_MODE,
    SERVICE_SET_TEMPERATURE,
    HVACAction,
    HVACMode,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_TEMPERATURE,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
)
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.hvac_extras.const import CONF_MIN_CYCLE, CONF_MODE, MODE_COOL

from .conftest import CLIMATE, POWER, PROBLEM, SENSOR, SWITCH


async def _set_mode(hass: HomeAssistant, mode: HVACMode) -> None:
    await hass.services.async_call(
        CLIMATE_DOMAIN,
        SERVICE_SET_HVAC_MODE,
        {ATTR_ENTITY_ID: CLIMATE, ATTR_HVAC_MODE: mode},
        blocking=True,
    )
    await hass.async_block_till_done()


async def _set_target(hass: HomeAssistant, target: float) -> None:
    await hass.services.async_call(
        CLIMATE_DOMAIN,
        SERVICE_SET_TEMPERATURE,
        {ATTR_ENTITY_ID: CLIMATE, ATTR_TEMPERATURE: target},
        blocking=True,
    )
    await hass.async_block_till_done()


async def _set_temp(hass: HomeAssistant, temp: str) -> None:
    hass.states.async_set(SENSOR, temp, {"unit_of_measurement": "°C"})
    await hass.async_block_till_done()


async def _tick(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, delta: timedelta
) -> None:
    freezer.tick(delta)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


def _switch(hass: HomeAssistant) -> str:
    return hass.states.get(SWITCH).state


async def test_starts_off(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """The thermostat starts off at the default target and leaves the switch alone."""
    state = hass.states.get(CLIMATE)
    assert state.state == HVACMode.OFF
    assert state.attributes[ATTR_TEMPERATURE] == 21.0
    assert state.attributes["current_temperature"] == 20.0
    assert state.attributes["hvac_modes"] == [HVACMode.OFF, HVACMode.HEAT]
    assert _switch(hass) == STATE_OFF


async def test_heating(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """Heating turns on at target - tolerance and off above target + tolerance."""
    await _set_mode(hass, HVACMode.HEAT)
    assert _switch(hass) == STATE_ON  # 20.0 <= 21 - 0.5
    assert hass.states.get(CLIMATE).attributes[ATTR_HVAC_ACTION] == HVACAction.HEATING

    await _set_temp(hass, "21.5")
    assert _switch(hass) == STATE_ON  # within the tolerance
    await _set_temp(hass, "21.6")
    assert _switch(hass) == STATE_OFF
    assert hass.states.get(CLIMATE).attributes[ATTR_HVAC_ACTION] == HVACAction.IDLE

    await _set_temp(hass, "20.6")
    assert _switch(hass) == STATE_OFF  # within the tolerance
    await _set_temp(hass, "20.5")
    assert _switch(hass) == STATE_ON


async def test_target_change(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """A new target switches at once."""
    await _set_mode(hass, HVACMode.HEAT)
    assert _switch(hass) == STATE_ON
    await _set_target(hass, 19.0)
    assert _switch(hass) == STATE_OFF


async def test_turning_off(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """Turning the thermostat off turns the unit off and keeps it off."""
    await _set_mode(hass, HVACMode.HEAT)
    assert _switch(hass) == STATE_ON
    await _set_mode(hass, HVACMode.OFF)
    assert _switch(hass) == STATE_OFF
    await _set_temp(hass, "15.0")
    assert _switch(hass) == STATE_OFF


@pytest.mark.parametrize("extra_options", [{CONF_MODE: MODE_COOL}])
async def test_cooling(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """Cooling turns on above the target and off below it."""
    state = hass.states.get(CLIMATE)
    assert state.attributes["hvac_modes"] == [HVACMode.OFF, HVACMode.COOL]
    assert state.attributes[ATTR_TEMPERATURE] == 24.0
    await _set_mode(hass, HVACMode.COOL)
    assert _switch(hass) == STATE_OFF
    await _set_temp(hass, "24.5")
    assert _switch(hass) == STATE_ON
    assert hass.states.get(CLIMATE).attributes[ATTR_HVAC_ACTION] == HVACAction.COOLING
    await _set_temp(hass, "23.4")
    assert _switch(hass) == STATE_OFF


@pytest.mark.parametrize("extra_options", [{CONF_MIN_CYCLE: {"minutes": 5}}])
async def test_min_cycle(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, setup: MockConfigEntry
) -> None:
    """The unit stays on for the minimum cycle, then the periodic check turns it off."""
    await _tick(hass, freezer, timedelta(minutes=10))
    await _set_mode(hass, HVACMode.HEAT)
    assert _switch(hass) == STATE_ON

    await _set_temp(hass, "23.0")
    assert _switch(hass) == STATE_ON

    await _tick(hass, freezer, timedelta(minutes=4))
    assert _switch(hass) == STATE_ON
    await _set_temp(hass, "23.1")
    await _tick(hass, freezer, timedelta(minutes=1, seconds=30))
    assert _switch(hass) == STATE_OFF


async def test_unavailable_sensor(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """Without a temperature the unit is turned off and a problem is reported."""
    await _set_mode(hass, HVACMode.HEAT)
    assert _switch(hass) == STATE_ON
    await _set_temp(hass, STATE_UNAVAILABLE)
    assert _switch(hass) == STATE_OFF
    problem = hass.states.get(PROBLEM)
    assert problem.state == STATE_ON
    assert problem.attributes["reason"] == "sensor_unavailable"

    await _set_temp(hass, "20.0")
    assert _switch(hass) == STATE_ON


async def test_stale_sensor(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, setup: MockConfigEntry
) -> None:
    """A sensor that stopped reporting turns the unit off."""
    hass.states.async_set(POWER, "800", {"unit_of_measurement": "W"})
    await _set_mode(hass, HVACMode.HEAT)
    assert _switch(hass) == STATE_ON
    assert hass.states.get(PROBLEM).state == STATE_OFF

    await _tick(hass, freezer, timedelta(minutes=31))
    assert _switch(hass) == STATE_OFF
    assert hass.states.get(PROBLEM).attributes["reason"] == "sensor_stale"


async def test_unavailable_switch(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """An unavailable switch is reported and not commanded."""
    hass.states.async_set(SWITCH, STATE_UNAVAILABLE)
    await _set_mode(hass, HVACMode.HEAT)
    assert hass.states.get(PROBLEM).attributes["reason"] == "switch_unavailable"
    assert hass.states.get(CLIMATE).attributes[ATTR_HVAC_ACTION] == HVACAction.IDLE
    assert _switch(hass) == STATE_UNAVAILABLE


async def test_no_power(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, setup: MockConfigEntry
) -> None:
    """A unit that draws no power while switched on is reported after the delay."""
    await _set_mode(hass, HVACMode.HEAT)
    assert _switch(hass) == STATE_ON

    await _tick(hass, freezer, timedelta(minutes=1))
    assert hass.states.get(PROBLEM).state == STATE_OFF

    await _tick(hass, freezer, timedelta(minutes=1, seconds=30))
    problem = hass.states.get(PROBLEM)
    assert problem.state == STATE_ON
    assert problem.attributes["reason"] == "no_power"

    hass.states.async_set(POWER, "850", {"unit_of_measurement": "W"})
    await hass.async_block_till_done()
    assert hass.states.get(PROBLEM).state == STATE_OFF
    assert hass.states.get(CLIMATE).attributes["current_power"] == 850.0


async def test_restore(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """The mode and the target survive a reload."""
    await _set_target(hass, 22.5)
    await _set_mode(hass, HVACMode.HEAT)
    assert await hass.config_entries.async_reload(setup.entry_id)
    await hass.async_block_till_done()
    state = hass.states.get(CLIMATE)
    assert state.state == HVACMode.HEAT
    assert state.attributes[ATTR_TEMPERATURE] == 22.5
