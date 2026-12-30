"""Switch platform for LED Action carousel auto-rotation."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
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
    async_add_entities([LedActionAutoRotateSwitch(coordinator)])


class LedActionAutoRotateSwitch(LedActionEntity, SwitchEntity):
    """Toggle automatic page rotation on/off."""

    _attr_translation_key = "auto_rotate"
    _attr_icon = "mdi:autorenew"

    def __init__(self, coordinator: LedActionCoordinator) -> None:
        super().__init__(coordinator, "auto_rotate")

    @property
    def is_on(self) -> bool:
        return self.coordinator.auto_rotate

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_auto_rotate(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_auto_rotate(False)
