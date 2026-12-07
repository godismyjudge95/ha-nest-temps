"""Config flow: paste the Google oauth_token cookie, store a master token."""

from __future__ import annotations

import logging
from typing import Any

from aiohttp import ClientError
from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_USERNAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import voluptuous as vol

from .api import FoyerAuthError, FoyerClient, FoyerError
from .auth import AuthenticationError, async_exchange_oauth_token
from .const import (
    BROWSE_SETUP_URL,
    CONF_ANDROID_ID,
    CONF_MASTER_TOKEN,
    CONF_OAUTH_TOKEN,
    DOMAIN,
    MASTER_TOKEN_PREFIX,
    OAUTH_TOKEN_PREFIX,
)

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema({vol.Required(CONF_OAUTH_TOKEN): str})


class NestTempsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Sign in with the same Google Home cookie as ha-google-home."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the oauth_token cookie from Embedded Setup."""
        errors: dict[str, str] = {}
        if user_input is not None:
            token = user_input[CONF_OAUTH_TOKEN].strip()
            if token.startswith("oauth_token="):
                token = token.split("=", 1)[1].strip()
            if not token.startswith(OAUTH_TOKEN_PREFIX):
                errors["base"] = "invalid_auth"
            else:
                try:
                    data = await self._async_from_oauth_token(token)
                except AuthenticationError:
                    errors["base"] = "invalid_auth"
                except FoyerAuthError:
                    errors["base"] = "foyer_auth"
                except (FoyerError, ClientError):
                    errors["base"] = "cannot_connect"
                except ValueError:
                    errors["base"] = "invalid_auth"
                else:
                    if not data["sensors"]:
                        return self.async_abort(reason="no_sensors")
                    unique_id = data[CONF_USERNAME] or data[CONF_ANDROID_ID]
                    await self.async_set_unique_id(unique_id)
                    if self.source == SOURCE_REAUTH:
                        self._abort_if_unique_id_mismatch(reason="unique_id_mismatch")
                        return self.async_update_reload_and_abort(
                            self._get_reauth_entry(),
                            data_updates={
                                CONF_MASTER_TOKEN: data[CONF_MASTER_TOKEN],
                                CONF_ANDROID_ID: data[CONF_ANDROID_ID],
                                CONF_USERNAME: data[CONF_USERNAME],
                            },
                        )
                    self._abort_if_unique_id_configured()
                    title = data[CONF_USERNAME] or "Nest Room Temperatures"
                    return self.async_create_entry(
                        title=title,
                        data={
                            CONF_MASTER_TOKEN: data[CONF_MASTER_TOKEN],
                            CONF_ANDROID_ID: data[CONF_ANDROID_ID],
                            CONF_USERNAME: data[CONF_USERNAME],
                        },
                    )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
            description_placeholders={"url": BROWSE_SETUP_URL},
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        """Ask for a fresh oauth_token cookie."""
        return await self.async_step_user()

    async def _async_from_oauth_token(self, oauth_token: str) -> dict[str, Any]:
        session = async_get_clientsession(self.hass)
        tokens = await async_exchange_oauth_token(session, oauth_token)
        if not tokens.master_token or not tokens.master_token.startswith(MASTER_TOKEN_PREFIX):
            raise ValueError("Google did not return a master token")
        await tokens.async_ensure_token_valid()
        client = FoyerClient(session, tokens)
        sensors = await client.async_get_sensors()
        _LOGGER.warning("Foyer listed %s Nest Temperature Sensors", len(sensors))
        return {
            CONF_MASTER_TOKEN: tokens.master_token,
            CONF_ANDROID_ID: tokens.android_id,
            CONF_USERNAME: tokens.email,
            "sensors": sensors,
        }
