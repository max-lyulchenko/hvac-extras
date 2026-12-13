"""Constants of HVAC Extras."""

from datetime import timedelta
from typing import Final

DOMAIN: Final = "hvac_extras"

CONF_TEMPERATURE_SENSOR: Final = "temperature_sensor"
CONF_SWITCH: Final = "switch"
CONF_POWER_SENSOR: Final = "power_sensor"
CONF_MODE: Final = "mode"
CONF_TOLERANCE: Final = "tolerance"
CONF_MIN_CYCLE: Final = "min_cycle_duration"
CONF_SENSOR_TIMEOUT: Final = "sensor_timeout"
CONF_POWER_THRESHOLD: Final = "power_threshold"
CONF_FAULT_DELAY: Final = "fault_delay"
CONF_MIN_TEMP: Final = "min_temp"
CONF_MAX_TEMP: Final = "max_temp"
CONF_TARGET_STEP: Final = "target_temp_step"

MODE_HEAT: Final = "heat"
MODE_COOL: Final = "cool"

DEFAULT_TOLERANCE: Final = 0.3
DEFAULT_MIN_CYCLE: Final = timedelta(minutes=5)
DEFAULT_SENSOR_TIMEOUT: Final = timedelta(minutes=30)
DEFAULT_POWER_THRESHOLD: Final = 10.0
DEFAULT_FAULT_DELAY: Final = timedelta(minutes=2)
DEFAULT_TARGET_STEP: Final = "0.5"
# Target temperature when nothing was restored, in °C
DEFAULT_TARGET_HEAT: Final = 21.0
DEFAULT_TARGET_COOL: Final = 24.0

# How often the thermostat checks for stale readings, faults and a finished
# minimum cycle
CHECK_INTERVAL: Final = timedelta(seconds=30)

# Reasons of the problem binary sensor
FAULT_SWITCH_UNAVAILABLE: Final = "switch_unavailable"
FAULT_SENSOR_UNAVAILABLE: Final = "sensor_unavailable"
FAULT_SENSOR_STALE: Final = "sensor_stale"
FAULT_NO_POWER: Final = "no_power"
FAULT_POWER_UNAVAILABLE: Final = "power_sensor_unavailable"

ATTR_CURRENT_POWER: Final = "current_power"
ATTR_FAULT: Final = "fault"
ATTR_REASON: Final = "reason"


def signal_fault(entry_id: str) -> str:
    """Return the dispatcher signal sent when the fault of an entry changes."""
    return f"{DOMAIN}_{entry_id}_fault"
