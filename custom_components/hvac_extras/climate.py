"""Thermostat of HVAC Extras."""

import asyncio
from datetime import datetime, timedelta
import logging
import math
from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_TEMPERATURE,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfTemperature,
)
from homeassistant.core import (
    DOMAIN as HOMEASSISTANT_DOMAIN,
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import TemperatureConverter

from . import HvacExtrasConfigEntry
from .const import (
    ATTR_CURRENT_POWER,
    ATTR_FAULT,
    CHECK_INTERVAL,
    CONF_FAULT_DELAY,
    CONF_MAX_TEMP,
    CONF_MIN_CYCLE,
    CONF_MIN_TEMP,
    CONF_MODE,
    CONF_POWER_SENSOR,
    CONF_POWER_THRESHOLD,
    CONF_SENSOR_TIMEOUT,
    CONF_SWITCH,
    CONF_TARGET_STEP,
    CONF_TEMPERATURE_SENSOR,
    CONF_TOLERANCE,
    DEFAULT_FAULT_DELAY,
    DEFAULT_MIN_CYCLE,
    DEFAULT_POWER_THRESHOLD,
    DEFAULT_SENSOR_TIMEOUT,
    DEFAULT_TARGET_COOL,
    DEFAULT_TARGET_HEAT,
    DEFAULT_TARGET_STEP,
    DEFAULT_TOLERANCE,
    DOMAIN,
    FAULT_NO_POWER,
    FAULT_POWER_UNAVAILABLE,
    FAULT_SENSOR_STALE,
    FAULT_SENSOR_UNAVAILABLE,
    FAULT_SWITCH_UNAVAILABLE,
    MODE_COOL,
    signal_fault,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HvacExtrasConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the thermostat."""
    async_add_entities([HvacExtrasClimate(hass, entry)])


def _duration(value: dict[str, float] | None, default: timedelta) -> timedelta:
    """Return a duration selector value as a timedelta."""
    return default if value is None else timedelta(**value)


def _number(state: State | None) -> float | None:
    """Return the state as a finite number, or None."""
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    try:
        value = float(state.state)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


class HvacExtrasClimate(ClimateEntity, RestoreEntity):
    """Keeps the temperature of an external sensor by switching the HVAC unit."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_should_poll = False

    def __init__(self, hass: HomeAssistant, entry: HvacExtrasConfigEntry) -> None:
        """Initialize the thermostat."""
        options = entry.options
        self._entry = entry
        self._sensor_id: str = options[CONF_TEMPERATURE_SENSOR]
        self._switch_id: str = options[CONF_SWITCH]
        self._power_id: str | None = options.get(CONF_POWER_SENSOR) or None
        self._cooling = options.get(CONF_MODE) == MODE_COOL
        self._active_mode = HVACMode.COOL if self._cooling else HVACMode.HEAT
        self._tolerance: float = options.get(CONF_TOLERANCE, DEFAULT_TOLERANCE)
        self._min_cycle = _duration(options.get(CONF_MIN_CYCLE), DEFAULT_MIN_CYCLE)
        self._sensor_timeout = _duration(
            options.get(CONF_SENSOR_TIMEOUT), DEFAULT_SENSOR_TIMEOUT
        )
        self._power_threshold: float = options.get(
            CONF_POWER_THRESHOLD, DEFAULT_POWER_THRESHOLD
        )
        self._fault_delay = _duration(
            options.get(CONF_FAULT_DELAY), DEFAULT_FAULT_DELAY
        )

        self._attr_unique_id = entry.entry_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="HVAC Extras",
            model="Thermostat",
            entry_type=DeviceEntryType.SERVICE,
        )
        self._attr_temperature_unit = hass.config.units.temperature_unit
        self._attr_hvac_modes = [HVACMode.OFF, self._active_mode]
        self._attr_hvac_mode = HVACMode.OFF
        self._attr_supported_features = (
            ClimateEntityFeature.TARGET_TEMPERATURE
            | ClimateEntityFeature.TURN_ON
            | ClimateEntityFeature.TURN_OFF
        )
        if CONF_MIN_TEMP in options:
            self._attr_min_temp = options[CONF_MIN_TEMP]
        if CONF_MAX_TEMP in options:
            self._attr_max_temp = options[CONF_MAX_TEMP]
        self._attr_target_temperature_step = float(
            options.get(CONF_TARGET_STEP, DEFAULT_TARGET_STEP)
        )
        self._attr_target_temperature = None
        self._attr_current_temperature = None

        self._power: float | None = None
        self._sensor_stale = False
        self._lock = asyncio.Lock()

    # Readings

    @property
    def _switch_state(self) -> State | None:
        """Return the state of the switch, or None while it is unavailable."""
        state = self.hass.states.get(self._switch_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        return state

    @property
    def _switch_on(self) -> bool:
        """Return true if the switch is available and on."""
        return (state := self._switch_state) is not None and state.state == STATE_ON

    def _since(self, moment: datetime) -> timedelta:
        return dt_util.utcnow() - moment

    @callback
    def _read_sensors(self) -> None:
        """Read the temperature and the power, and check if the sensor is stale."""
        sensor = self.hass.states.get(self._sensor_id)
        self._attr_current_temperature = _number(sensor)
        self._sensor_stale = bool(
            sensor is not None
            and self._attr_current_temperature is not None
            and self._sensor_timeout
            and self._since(sensor.last_reported) > self._sensor_timeout
        )
        if self._power_id is not None:
            self._power = _number(self.hass.states.get(self._power_id))

    @callback
    def _update_fault(self) -> None:
        """Work out the fault and tell the problem sensor when it changes."""
        fault: str | None = None
        switch = self._switch_state
        if switch is None:
            fault = FAULT_SWITCH_UNAVAILABLE
        elif self._attr_current_temperature is None:
            fault = FAULT_SENSOR_UNAVAILABLE
        elif self._sensor_stale:
            fault = FAULT_SENSOR_STALE
        elif self._power_id is not None:
            if self._power is None:
                fault = FAULT_POWER_UNAVAILABLE
            elif (
                switch.state == STATE_ON
                and self._power < self._power_threshold
                and self._since(switch.last_changed) >= self._fault_delay
            ):
                fault = FAULT_NO_POWER

        data = self._entry.runtime_data
        if fault != data.fault:
            if fault is not None:
                _LOGGER.warning("%s: %s", self.entity_id, fault)
            data.fault = fault
            async_dispatcher_send(self.hass, signal_fault(self._entry.entry_id))

    # Control

    async def _async_control(self) -> None:
        """Switch the unit on or off to keep the target temperature."""
        async with self._lock:
            if self._attr_hvac_mode == HVACMode.OFF:
                return
            switch = self._switch_state
            if switch is None:
                return
            is_on = switch.state == STATE_ON
            temp = self._attr_current_temperature
            if temp is None or self._sensor_stale:
                # Never run the unit blind
                if is_on:
                    _LOGGER.warning(
                        "%s: no fresh temperature, turning %s off",
                        self.entity_id,
                        self._switch_id,
                    )
                    await self._async_switch(False)
                return
            target = self._attr_target_temperature
            if target is None:
                return

            low = target - self._tolerance
            high = target + self._tolerance
            if self._cooling:
                turn_on, turn_off = temp >= high, temp < low
            else:
                turn_on, turn_off = temp <= low, temp > high
            if (turn_on and not is_on) or (turn_off and is_on):
                # Spare the unit short cycles; the periodic check comes back
                if self._since(switch.last_changed) < self._min_cycle:
                    return
                await self._async_switch(not is_on)

    async def _async_switch(self, on: bool) -> None:
        """Turn the switch on or off."""
        try:
            await self.hass.services.async_call(
                HOMEASSISTANT_DOMAIN,
                SERVICE_TURN_ON if on else SERVICE_TURN_OFF,
                {ATTR_ENTITY_ID: self._switch_id},
                blocking=True,
                context=self._context,
            )
        except HomeAssistantError as err:
            _LOGGER.warning(
                "%s: could not turn %s %s: %s",
                self.entity_id,
                self._switch_id,
                "on" if on else "off",
                err,
            )

    @callback
    def _async_refresh(self) -> None:
        """Read everything, update the fault and the state, then control."""
        self._read_sensors()
        self._update_fault()
        self.async_write_ha_state()
        self.hass.async_create_task(self._async_control(), eager_start=True)

    # Lifecycle

    async def async_added_to_hass(self) -> None:
        """Restore the settings and follow the sensors and the switch."""
        await super().async_added_to_hass()

        if (last := await self.async_get_last_state()) is not None:
            if last.state in self._attr_hvac_modes:
                self._attr_hvac_mode = HVACMode(last.state)
            if (target := last.attributes.get(ATTR_TEMPERATURE)) is not None:
                self._attr_target_temperature = float(target)
        if self._attr_target_temperature is None:
            self._attr_target_temperature = TemperatureConverter.convert(
                DEFAULT_TARGET_COOL if self._cooling else DEFAULT_TARGET_HEAT,
                UnitOfTemperature.CELSIUS,
                self._attr_temperature_unit,
            )

        @callback
        def _state_changed(event: Event[EventStateChangedData]) -> None:
            self._async_refresh()

        @callback
        def _tick(now: datetime) -> None:
            self._async_refresh()

        @callback
        def _started(hass: HomeAssistant) -> None:
            entities = [self._sensor_id, self._switch_id]
            if self._power_id is not None:
                entities.append(self._power_id)
            self.async_on_remove(
                async_track_state_change_event(hass, entities, _state_changed)
            )
            self.async_on_remove(async_track_time_interval(hass, _tick, CHECK_INTERVAL))
            self._async_refresh()

        self.async_on_remove(async_at_started(self.hass, _started))
        self._read_sensors()

    # Climate

    @property
    def hvac_action(self) -> HVACAction:
        """Return what the unit is doing."""
        if self._attr_hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        if self._switch_on:
            return HVACAction.COOLING if self._cooling else HVACAction.HEATING
        return HVACAction.IDLE

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the power of the unit and the fault."""
        return {
            ATTR_CURRENT_POWER: self._power,
            ATTR_FAULT: self._entry.runtime_data.fault,
        }

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Turn the thermostat on or off."""
        self._attr_hvac_mode = hvac_mode
        self.async_write_ha_state()
        if hvac_mode == HVACMode.OFF:
            async with self._lock:
                if self._switch_on:
                    await self._async_switch(False)
        else:
            await self._async_control()

    async def async_turn_on(self) -> None:
        """Turn the thermostat on."""
        await self.async_set_hvac_mode(self._active_mode)

    async def async_turn_off(self) -> None:
        """Turn the thermostat off."""
        await self.async_set_hvac_mode(HVACMode.OFF)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set the target temperature."""
        if (temperature := kwargs.get(ATTR_TEMPERATURE)) is None:
            return
        self._attr_target_temperature = float(temperature)
        self.async_write_ha_state()
        await self._async_control()
