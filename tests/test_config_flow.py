"""Config flow: oauth_token cookie → master token."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest

from custom_components.nest_temps.api import FoyerAuthError
from custom_components.nest_temps.const import (
    CONF_ANDROID_ID,
    CONF_MASTER_TOKEN,
    CONF_OAUTH_TOKEN,
    DOMAIN,
)
from custom_components.nest_temps.foyer import RoomSensor, SensorReading

BEDROOM = "b914bac8-74fa-4dd3-a35b-7c3de3e7ce1e"
OAUTH = "oauth2_4/" + "A" * 40
MASTER = "aas_et/" + "B" * 80


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Let HA load custom_components."""


def _tokens() -> MagicMock:
    tokens = MagicMock()
    tokens.master_token = MASTER
    tokens.android_id = "android-1"
    tokens.email = "user@example.com"
    tokens.async_ensure_token_valid = AsyncMock()
    return tokens


def _sensors() -> dict[str, tuple[RoomSensor, SensorReading]]:
    return {
        BEDROOM: (
            RoomSensor(device_id=BEDROOM, name="Bedroom", room="Bedroom"),
            SensorReading(temperature_c=21.7, battery=100, online=True),
        )
    }


async def test_user_rejects_wrong_prefix(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_OAUTH_TOKEN: "not-a-cookie"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_user_creates_entry(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    with (
        patch(
            "custom_components.nest_temps.config_flow.async_exchange_oauth_token",
            new=AsyncMock(return_value=_tokens()),
        ),
        patch(
            "custom_components.nest_temps.config_flow.FoyerClient.async_get_sensors",
            new=AsyncMock(return_value=_sensors()),
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_OAUTH_TOKEN: f"oauth_token={OAUTH}"}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "user@example.com"
    assert result["data"] == {
        CONF_MASTER_TOKEN: MASTER,
        CONF_ANDROID_ID: "android-1",
        CONF_USERNAME: "user@example.com",
    }


async def test_user_creates_entry_without_sensors(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    with (
        patch(
            "custom_components.nest_temps.config_flow.async_exchange_oauth_token",
            new=AsyncMock(return_value=_tokens()),
        ),
        patch(
            "custom_components.nest_temps.config_flow.FoyerClient.async_get_sensors",
            new=AsyncMock(return_value={}),
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_OAUTH_TOKEN: OAUTH}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_MASTER_TOKEN] == MASTER


async def test_user_foyer_auth(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    with (
        patch(
            "custom_components.nest_temps.config_flow.async_exchange_oauth_token",
            new=AsyncMock(return_value=_tokens()),
        ),
        patch(
            "custom_components.nest_temps.config_flow.FoyerClient.async_get_sensors",
            new=AsyncMock(side_effect=FoyerAuthError("Foyer 401")),
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_OAUTH_TOKEN: OAUTH}
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "foyer_auth"}
