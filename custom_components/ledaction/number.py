"""Number platform for LED Action carousel rotation interval."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, MAX_ROTATION_INTERVAL, MIN_ROTATION_INTERVAL
from .coordinator import LedActionCoordinator
from .entity import LedActionEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: LedActionCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([LedActionIntervalNumber(coordinator)])


class LedActionIntervalNumber(LedActionEntity, NumberEntity):
    """Rotation interval in seconds."""

    _attr_translation_key = "rotation_interval"
    _attr_icon = "mdi:timer-outline"
    _attr_native_min_value = MIN_ROTATION_INTERVAL
    _attr_native_max_value = MAX_ROTATION_INTERVAL
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: LedActionCoordinator) -> None:
        super().__init__(coordinator, "rotation_interval")

    @property
    def native_value(self) -> float:
        return float(self.coordinator.rotation_interval)

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_rotation_interval(int(value))
