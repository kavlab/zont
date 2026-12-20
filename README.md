# ZONT Smart Local — Home Assistant integration for ZONT controllers

Local Home Assistant integration for the **ZONT Smart New** controller connected
to a gas boiler. It talks to the controller directly over the local network
(WebSocket at `ws://<host>/ws`) — no ZONT cloud involved.

> **This integration is strictly read-only.** It only sends `req_ids` /
> `req_state` requests, never any control commands (`cmd`), so it cannot change
> any controller or boiler settings.

## Features

- Polls the controller once every 60 seconds (same as the WebUI) over WebSocket
  with `{"user": ..., "pass": ...}` authentication.
- Automatically discovers all devices configured on the controller
  (all 8 types known from the WebUI): heating circuits, heating modes,
  digital/analog temperature sensors, analog inputs, radio sensors,
  web elements and the boiler digital bus adapter.

### Entities created

Entity friendly names include the device name configured on the controller
(the ZONT WebUI is Russian, so those names typically come back in Russian).

| Device type (WebUI) | Entities |
|---|---|
| `temp_circuit` (heating circuit) | current temperature (`c`), target temperature (`s`), active mode (`m_id` → name from `heat_mode`), `fault` binary sensor (`f`) |
| `temp_sens_dig` / `temp_sens_an` | temperature (`t`, °C), `alarm` binary sensor (`trig`), entity goes unavailable when `a == 0` ("no communication") |
| `analog_inp` | value (`v`) with the unit from the WebUI (`u` index: V/kΩ/bar/km/h/rpm/L/L/h/%), device class VOLTAGE/PRESSURE where applicable; "alarm" inputs (`stype` in the state map or `u == 8`) become binary sensors with the text state in `state_text` |
| `radio_sens` | temperature (`t`, hidden when `t ≥ 6000`), humidity (`h`), battery (`b`, V), signal (`r` → dBm, converted like the WebUI does), `alarm` binary sensor (`trig`) |
| `web_elem` | text value (`stype 0`), switch state as a read-only binary sensor (`stype 1/2`), analog output in volts (`stype 3`, `s/10`) |
| `boiler_adapt` (boiler adapter) | supply temperature (`water`), return temperature (`return`), DHW temperature (`dhw`), modulation (`modul`, %), pressure (`press`, bar), error code (`err`), state (`state`: Off/On/Error), `error` binary sensor (`state == 2`) |
| `heat_mode` | no entities of its own (the payload carries no state); the active mode is visible on the circuit |

Battery and signal sensors and the error code are `diagnostic` entities.

## Installation

### HACS (custom repository)

1. *HACS → ⋮ → Custom repositories* → add this repository, category **Integration**.
2. Install **ZONT Smart Local**, restart Home Assistant.
3. *Settings → Devices & Services → Add Integration → ZONT Smart Local*.
4. Enter the controller IP address and the WebUI credentials.

### Manual

1. Copy `custom_components/zont_smart_local/` into `config/custom_components/`
   of your Home Assistant.
2. Restart HA and add the integration as above.

> Upgrading from v1.0: entities get new `unique_id`s (now prefixed with the
> config entry id). The simplest path is to remove the old integration entry
> and set it up again.

## Protocol (reverse-engineered from the controller WebUI, version 24.11.2)

1. Connect to `ws://<host>/ws`.
2. Send `{"user": "...", "pass": "..."}` → `{"auth": 200}` or `{"auth": 401}`.
3. Send `{"req_ids": <type>}` for each type in `[16, 20, 1, 27, 0, 8, 10, 6]`
   → `{"ids": [...]}` (one response per request).
4. Send `{"id": <id>, "req_state": 0}` for every device
   → `{"type": <type>, "id": <id>, ...fields...}`.
5. Refreshing: repeat step 4 every 60 seconds. The WebUI keeps the WebSocket
   open; the integration reconnects on every poll, which is more robust.

Type map: `0` analog_inp, `1` temp_sens_dig, `6` boiler_adapt, `8` radio_sens,
`10` web_elem, `16` temp_circuit, `20` heat_mode, `27` temp_sens_an.

Payload field names (`c`, `s`, `f`, `m_id`, `v`, `u`, `stype`, `trig`, `a`,
`t`, `h`, `b`, `r`, `water`, `return`, `modul`, `press`, `err`, `state`)
follow the controller protocol; raw payloads are exposed as entity attributes.

## Code layout

- `api.py` — pure WebSocket API client (aiohttp only, no HA dependencies).
- `coordinator.py` — `DataUpdateCoordinator`; auth errors trigger the reauth flow.
- `entity.py` — base entity: `DeviceInfo`, availability by the `a` field, attributes.
- `sensor.py`, `binary_sensor.py` — entity platforms.
- `config_flow.py` — setup with connection check and reauthentication.
- `const.py`, `strings.json`, `translations/{en,ru}.json` — constants and translations.

## License

MIT — see [LICENSE](LICENSE).
