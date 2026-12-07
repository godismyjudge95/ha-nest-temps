"""Nest Room Temperatures: read Nest KR1 sensors from Google Home Foyer."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import FoyerClient
from .auth import GlocalTokenSession
from .const import CONF_ANDROID_ID, CONF_MASTER_TOKEN, DOMAIN
from .coordinator import NestTempsCoordinator

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Create the Foyer client and sensors."""
    tokens = GlocalTokenSession(
        async_get_clientsession(hass),
        master_token=entry.data[CONF_MASTER_TOKEN],
        android_id=entry.data.get(CONF_ANDROID_ID),
        username=entry.data.get(CONF_USERNAME),
    )
    client = FoyerClient(async_get_clientsession(hass), tokens)
    coordinator = NestTempsCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok
