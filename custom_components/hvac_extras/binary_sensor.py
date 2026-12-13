"""Problem sensor of HVAC Extras."""

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HvacExtrasConfigEntry
from .const import ATTR_REASON, DOMAIN, signal_fault


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HvacExtrasConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the problem sensor."""
    async_add_entities([HvacExtrasProblem(entry)])


class HvacExtrasProblem(BinarySensorEntity):
    """On while the thermostat cannot work as it should, with the reason."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, entry: HvacExtrasConfigEntry) -> None:
        """Initialize the sensor."""
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_problem"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def is_on(self) -> bool:
        """Return true while there is a fault."""
        return self._entry.runtime_data.fault is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the reason of the fault."""
        return {ATTR_REASON: self._entry.runtime_data.fault}

    async def async_added_to_hass(self) -> None:
        """Follow the fault of the thermostat."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                signal_fault(self._entry.entry_id),
                self.async_write_ha_state,
            )
        )
