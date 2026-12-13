"""Config flow of HVAC Extras."""

from collections.abc import Mapping
from typing import Any, cast

try:  # Home Assistant 2026.x replaced voluptuous with probatio
    import probatio as vol
except ImportError:  # pragma: no cover
    import voluptuous as vol

from homeassistant.components.sensor import DOMAIN as SENSOR_DOMAIN, SensorDeviceClass
from homeassistant.const import CONF_NAME, DEGREE, UnitOfPower
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.schema_config_entry_flow import (
    SchemaCommonFlowHandler,
    SchemaConfigFlowHandler,
    SchemaFlowError,
    SchemaFlowFormStep,
)

from .const import (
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
    DEFAULT_POWER_THRESHOLD,
    DEFAULT_TARGET_STEP,
    DEFAULT_TOLERANCE,
    DOMAIN,
    MODE_COOL,
    MODE_HEAT,
)


def _duration() -> selector.DurationSelector:
    return selector.DurationSelector(selector.DurationSelectorConfig())


def _degrees() -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            mode=selector.NumberSelectorMode.BOX, unit_of_measurement=DEGREE, step=0.1
        )
    )


OPTIONS_SCHEMA = {
    vol.Required(CONF_TEMPERATURE_SENSOR): selector.EntitySelector(
        selector.EntitySelectorConfig(
            domain=SENSOR_DOMAIN, device_class=SensorDeviceClass.TEMPERATURE
        )
    ),
    vol.Required(CONF_SWITCH): selector.EntitySelector(
        selector.EntitySelectorConfig(domain=["switch", "input_boolean"])
    ),
    vol.Optional(CONF_POWER_SENSOR): selector.EntitySelector(
        selector.EntitySelectorConfig(
            domain=SENSOR_DOMAIN, device_class=SensorDeviceClass.POWER
        )
    ),
    vol.Required(CONF_MODE, default=MODE_HEAT): selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[MODE_HEAT, MODE_COOL],
            translation_key=CONF_MODE,
            mode=selector.SelectSelectorMode.LIST,
        )
    ),
    vol.Required(CONF_TOLERANCE, default=DEFAULT_TOLERANCE): _degrees(),
    vol.Optional(CONF_MIN_CYCLE): _duration(),
    vol.Optional(CONF_SENSOR_TIMEOUT): _duration(),
    vol.Required(
        CONF_POWER_THRESHOLD, default=DEFAULT_POWER_THRESHOLD
    ): selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement=UnitOfPower.WATT,
        )
    ),
    vol.Optional(CONF_FAULT_DELAY): _duration(),
    vol.Optional(CONF_MIN_TEMP): _degrees(),
    vol.Optional(CONF_MAX_TEMP): _degrees(),
    vol.Required(
        CONF_TARGET_STEP, default=DEFAULT_TARGET_STEP
    ): selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=["0.1", "0.5", "1"], mode=selector.SelectSelectorMode.DROPDOWN
        )
    ),
}

CONFIG_SCHEMA = {vol.Required(CONF_NAME): selector.TextSelector(), **OPTIONS_SCHEMA}


async def _validate(
    handler: SchemaCommonFlowHandler, user_input: dict[str, Any]
) -> dict[str, Any]:
    """Check the input."""
    if user_input[CONF_TOLERANCE] < 0:
        raise SchemaFlowError("negative_tolerance")
    if (
        CONF_MIN_TEMP in user_input
        and CONF_MAX_TEMP in user_input
        and user_input[CONF_MIN_TEMP] >= user_input[CONF_MAX_TEMP]
    ):
        raise SchemaFlowError("min_max_temp")
    if user_input[CONF_SWITCH] == user_input.get(CONF_POWER_SENSOR):
        raise SchemaFlowError("same_entity")
    return user_input


CONFIG_FLOW = {
    "user": SchemaFlowFormStep(vol.Schema(CONFIG_SCHEMA), validate_user_input=_validate)
}
OPTIONS_FLOW = {
    "init": SchemaFlowFormStep(
        vol.Schema(OPTIONS_SCHEMA), validate_user_input=_validate
    )
}


class ConfigFlowHandler(SchemaConfigFlowHandler, domain=DOMAIN):
    """Handle the config and options flows."""

    config_flow = CONFIG_FLOW
    options_flow = OPTIONS_FLOW
    options_flow_reloads = True

    @callback
    def async_config_entry_title(self, options: Mapping[str, Any]) -> str:
        """Return the title of the entry."""
        return cast(str, options[CONF_NAME])
