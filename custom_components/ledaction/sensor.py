"""Diagnostic sensor platform for LED Action panel status."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import LedActionCoordinator
from .entity import LedActionEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: LedActionCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            LedActionStatusSensor(coordinator),
            LedActionActivePageSensor(coordinator),
            LedActionLatencySensor(coordinator),
        ]
    )


class LedActionStatusSensor(LedActionEntity, SensorEntity):
    """BLE connection status sensor."""

    _attr_translation_key = "status"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:bluetooth"

    def __init__(self, coordinator: LedActionCoordinator) -> None:
        super().__init__(coordinator, "status")

    @property
    def native_value(self) -> str:
        return self.coordinator.status

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        return {
            "address": self.coordinator.address,
            "last_error": self.coordinator.last_error,
        }


class LedActionActivePageSensor(LedActionEntity, SensorEntity):
    """Name of the currently displayed page."""

    _attr_translation_key = "current_page"
    _attr_icon = "mdi:page-layout-header"

    def __init__(self, coordinator: LedActionCoordinator) -> None:
        super().__init__(coordinator, "current_page")

    @property
    def native_value(self) -> str:
        return self.coordinator.active_page_label


class LedActionLatencySensor(LedActionEntity, SensorEntity):
    """Round-trip BLE frame upload latency in milliseconds."""

    _attr_translation_key = "frame_latency"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = UnitOfTime.MILLISECONDS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:speedometer"

    def __init__(self, coordinator: LedActionCoordinator) -> None:
        super().__init__(coordinator, "frame_latency")

    @property
    def native_value(self) -> float | None:
        return self.coordinator.last_frame_ms
