"""Poll Foyer for Nest room temperatures."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import FoyerAuthError, FoyerClient, FoyerError
from .const import DOMAIN, UPDATE_INTERVAL
from .foyer import RoomSensor, SensorReading

_LOGGER = logging.getLogger(__name__)

type NestTempsData = dict[str, tuple[RoomSensor, SensorReading]]


class NestTempsCoordinator(DataUpdateCoordinator[NestTempsData]):
    """Refresh Nest Temperature Sensor readings."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: FoyerClient) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=UPDATE_INTERVAL
        )
        self.client = client

    async def _async_update_data(self) -> NestTempsData:
        try:
            return await self.client.async_get_sensors()
        except FoyerAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FoyerError as err:
            raise UpdateFailed(str(err)) from err
