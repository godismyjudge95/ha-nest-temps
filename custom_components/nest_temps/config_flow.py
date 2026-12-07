"""OAuth2 config flow: Google sign-in in the browser, then Foyer."""

from __future__ import annotations

import logging
from typing import Any

from aiohttp import ClientTimeout
from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlowResult
from homeassistant.helpers import config_entry_oauth2_flow
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import FoyerAuthError, FoyerClient, FoyerError
from .const import DOMAIN, SCOPES, USERINFO_URL

_LOGGER = logging.getLogger(__name__)


class NestTempsFlowHandler(config_entry_oauth2_flow.AbstractOAuth2FlowHandler, domain=DOMAIN):
    """Handle Google OAuth for Foyer."""

    DOMAIN = DOMAIN
    VERSION = 1

    @property
    def logger(self) -> logging.Logger:
        """Return the logger."""
        return _LOGGER

    @property
    def extra_authorize_data(self) -> dict[str, Any]:
        """Request Foyer scopes and a refresh token."""
        return {
            "scope": " ".join(SCOPES),
            "access_type": "offline",
            "prompt": "consent",
        }

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Start OAuth, or tell the user to add Application Credentials first."""
        implementations = await config_entry_oauth2_flow.async_get_implementations(
            self.hass, self.DOMAIN
        )
        if not implementations:
            return self.async_abort(reason="missing_credentials")
        return await super().async_step_user(user_input)

    async def async_oauth_create_entry(self, data: dict) -> ConfigFlowResult:
        """Create the entry after Google returns tokens."""
        token = data["token"]["access_token"]
        unique_id = await self._async_user_id(token)
        await self.async_set_unique_id(unique_id)
        if self.source == SOURCE_REAUTH:
            self._abort_if_unique_id_mismatch()
            return self.async_update_reload_and_abort(self._get_reauth_entry(), data=data)
        self._abort_if_unique_id_configured()

        client = FoyerClient(async_get_clientsession(self.hass), _TokenSession(token))
        try:
            sensors = await client.async_get_sensors()
        except FoyerAuthError:
            return self.async_abort(reason="foyer_auth")
        except FoyerError:
            return self.async_abort(reason="cannot_connect")
        if not sensors:
            return self.async_abort(reason="no_sensors")
        return self.async_create_entry(title="Nest Room Temperatures", data=data)

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        """Reauthenticate when Foyer rejects the token."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm reauth."""
        if user_input is None:
            return self.async_show_form(step_id="reauth_confirm")
        return await self.async_step_user()

    async def _async_user_id(self, access_token: str) -> str:
        session = async_get_clientsession(self.hass)
        async with session.get(
            USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=ClientTimeout(total=30),
        ) as response:
            if response.status >= 400:
                return access_token[:16]
            info = await response.json()
        return str(info.get("sub") or info.get("email") or access_token[:16])


class _TokenSession:
    """Minimal OAuth2Session stand-in for the first Foyer probe."""

    def __init__(self, access_token: str) -> None:
        self.token = {"access_token": access_token}

    async def async_ensure_token_valid(self) -> None:
        return None
