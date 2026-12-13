# HVAC Extras

A Home Assistant thermostat for an HVAC unit that is switched by a smart
(for example Zigbee) switch.

- Keeps the room at a target temperature read from an **external sensor**.
- Turns the unit on and off with the **smart switch**, never more often than
  the minimum cycle allows.
- Watches the **power** the unit draws.
- Reports problems with a problem binary sensor.

## What you get

For each thermostat you set up, a device with:

| Entity | What it does |
| --- | --- |
| `climate.<name>` | Off / Heat (or Off / Cool), target temperature, room temperature, `hvac_action` (heating, cooling, idle, off). Attributes `current_power` (W) and `fault`. Works with the standard thermostat card. |
| `binary_sensor.<name>_problem` | On while something is wrong; the `reason` attribute says what. |

Problem reasons:

| Reason | Meaning | What the thermostat does |
| --- | --- | --- |
| `switch_unavailable` | The smart switch is offline (Zigbee lost). | Can't switch; waits for it. |
| `sensor_unavailable` | The temperature sensor has no reading. | Turns the unit off. |
| `sensor_stale` | No reading for longer than the sensor timeout. | Turns the unit off. |
| `no_power` | The switch is on but the unit draws less than the running power for longer than the delay. | Reports only. |
| `power_sensor_unavailable` | The power sensor has no reading. | Reports only. |

## How it switches

Heating turns the unit on at *target − tolerance* or below and off above
*target + tolerance*; cooling does the opposite. After a switch the unit stays
as it is for the minimum cycle duration (default 5 minutes) to spare the
compressor. Turning the thermostat off turns the unit off at once. The mode and
the target survive restarts.

## Installation

HACS → ⋮ → Custom repositories → add this repository, type **Integration**.
Install **HVAC Extras**, restart Home Assistant, then add it in
Settings → Devices & services → Add integration → **HVAC Extras**.

Requires Home Assistant 2026.10 or newer.

## Settings

| Setting | Default |
| --- | --- |
| Temperature sensor | — (a temperature sensor) |
| HVAC switch | — (a switch or input boolean) |
| HVAC power sensor | none (optional) |
| Mode | Heating |
| Tolerance | 0.3° |
| Minimum cycle duration | 5 min |
| Sensor timeout (0 = off) | 30 min |
| Running power | 10 W |
| No power delay | 2 min |
| Minimum / maximum target | 7° / 35° |
| Target temperature step | 0.5 |

All settings can be changed later under **Configure**.

## Development

```sh
python -m venv .venv
.venv/Scripts/pip install -r requirements_test.txt   # .venv/bin on Linux
pytest
```

Home Assistant does not run on Windows. To run the tests there, put the stand-in
modules in `script/windows` on the path: `PYTHONPATH=script/windows pytest`.

After editing `strings.json`, run `python script/translations.py` to update
`translations/en.json`.

## License

Apache-2.0
