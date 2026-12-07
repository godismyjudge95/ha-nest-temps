"""Load the custom integration with mocked Foyer data."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nest_temps.const import DOMAIN
from custom_components.nest_temps.foyer import RoomSensor, SensorReading

BEDROOM = "b914bac8-74fa-4dd3-a35b-7c3de3e7ce1e"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Let HA load custom_components."""


async def test_sensors_from_foyer(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "auth_implementation": "nest_temps",
            "token": {
                "access_token": "token",
                "refresh_token": "refresh",
                "expires_at": 4102444800,
            },
        },
        unique_id="user-1",
    )
    entry.add_to_hass(hass)
    sensors = {
        BEDROOM: (
            RoomSensor(device_id=BEDROOM, name="Bedroom", room="Bedroom"),
            SensorReading(temperature_c=21.7, battery=100, online=True),
        )
    }
    with (
        patch(
            "custom_components.nest_temps.config_entry_oauth2_flow.async_get_config_entry_implementation",
            new=AsyncMock(return_value=object()),
        ),
        patch(
            "custom_components.nest_temps.api.FoyerClient.async_get_sensors",
            new=AsyncMock(return_value=sensors),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = hass.states.get("sensor.bedroom_temperature")
    assert state is not None
    assert state.state == "21.7"
    battery = hass.states.get("sensor.bedroom_battery")
    assert battery is not None
    assert battery.state == "100"
    assert await hass.config_entries.async_unload(entry.entry_id)
