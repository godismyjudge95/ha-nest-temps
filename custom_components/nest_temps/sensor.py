"""Temperature and battery sensors for Nest room sensors."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import NestTempsCoordinator
from .foyer import RoomSensor, SensorReading

SENSORS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    ),
    SensorEntityDescription(
        key="battery",
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Create sensors for each Nest Temperature Sensor."""
    coordinator: NestTempsCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[NestTempsSensor] = []
    for device_id in coordinator.data:
        entities.extend(
            NestTempsSensor(coordinator, device_id, description) for description in SENSORS
        )
    async_add_entities(entities)


class NestTempsSensor(CoordinatorEntity[NestTempsCoordinator], SensorEntity):
    """One value of one Nest Temperature Sensor."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: NestTempsCoordinator,
        device_id: str,
        description: SensorEntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._device_id = device_id
        sensor = coordinator.data[device_id][0]
        self._attr_unique_id = f"{device_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            manufacturer="Google Nest",
            model="Temperature Sensor",
            name=sensor.room or sensor.name,
        )

    @property
    def _sensor(self) -> tuple[RoomSensor, SensorReading] | None:
        return self.coordinator.data.get(self._device_id)

    @property
    def available(self) -> bool:
        """Unavailable when Foyer has no reading yet."""
        if not super().available or self._sensor is None:
            return False
        _info, reading = self._sensor
        if self.entity_description.key == "temperature":
            return reading.temperature_c is not None
        return reading.battery is not None

    @property
    def native_value(self) -> float | int | None:
        """Current temperature in Celsius, or battery percent."""
        if self._sensor is None:
            return None
        _info, reading = self._sensor
        if self.entity_description.key == "temperature":
            if reading.temperature_c is None:
                return None
            return round(reading.temperature_c, 1)
        return reading.battery
