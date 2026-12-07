# Nest Room Temperatures

Home Assistant integration that reads **Nest Temperature Sensors** (KR1 / remote comfort sensors) from Google Home Foyer. Official Nest SDM only reports the active sensor on the thermostat. This integration lists each room sensor.

It is unofficial. Google can change or close Foyer. It does not control the thermostat and it does not add Nest Protect.

## Sensors per device

| Sensor | Source |
|---|---|
| Temperature | Foyer `GetTraits` `ambientAirTemperatureC` (Fahrenheit is converted) |
| Battery | Foyer energy-storage trait when present (diagnostic) |

Poll interval: 5 minutes.

## Setup

1. In Google Cloud, use the same **Web application** OAuth client as the Nest integration. Authorized redirect URI: `https://my.home-assistant.io/redirect/oauth`.
2. Install through HACS as a custom repository (category: Integration).
3. Restart Home Assistant.
4. Settings → Devices & services → Application credentials → add **Nest Room Temperatures** with that Client ID and Secret.
5. Add **Nest Room Temperatures**. Home Assistant opens Google in the browser. Sign in. Google login cannot run in an iframe.

Foyer needs the `homegraph` and `nest-account` scopes. A Cloud Console client may show `invalid_scope`. If that happens, the sign-in cannot finish until Google grants those scopes to the client.

## Development

```bash
python3.14 -m venv .venv && .venv/bin/pip install -r requirements_test.txt
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/pytest
```
