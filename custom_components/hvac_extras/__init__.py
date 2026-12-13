"""HVAC Extras: a thermostat for an HVAC unit behind a smart switch.

It reads the room temperature from an external sensor, switches the unit with
a (Zigbee) smart switch, and watches the power the unit draws.
"""

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

PLATFORMS: list[Platform] = [Platform.CLIMATE, Platform.BINARY_SENSOR]


@dataclass
class HvacExtrasData:
    """State shared by the entities of one entry."""

    fault: str | None = None


type HvacExtrasConfigEntry = ConfigEntry[HvacExtrasData]


async def async_setup_entry(hass: HomeAssistant, entry: HvacExtrasConfigEntry) -> bool:
    """Set up HVAC Extras from a config entry."""
    entry.runtime_data = HvacExtrasData()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HvacExtrasConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
