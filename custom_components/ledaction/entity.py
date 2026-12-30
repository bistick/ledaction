"""Shared base entity for LED Action Home Assistant platforms."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, MANUFACTURER, MODEL_32X32, MODEL_64X16
from .coordinator import LedActionCoordinator


class LedActionEntity(Entity):
    """Base entity attached to a single LED Action panel device."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: LedActionCoordinator, key: str) -> None:
        self.coordinator = coordinator
        self._attr_unique_id = f"{coordinator.address}_{key}"
        model = MODEL_32X32 if coordinator.height >= 32 else MODEL_64X16
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.address)},
            connections={(CONNECTION_BLUETOOTH, coordinator.address)},
            name=coordinator.name,
            manufacturer=MANUFACTURER,
            model=model,
        )

    async def async_added_to_hass(self) -> None:
        """Subscribe to coordinator updates."""
        self.async_on_remove(self.coordinator.add_listener(self.async_write_ha_state))
