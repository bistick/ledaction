"""Light platform for LED Action panel power and hardware brightness."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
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
    async_add_entities([LedActionLight(coordinator)])


class LedActionLight(LedActionEntity, LightEntity):
    """Power ON/OFF and 1..100% hardware brightness control."""

    _attr_translation_key = "panel_light"
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    def __init__(self, coordinator: LedActionCoordinator) -> None:
        super().__init__(coordinator, "light")

    @property
    def is_on(self) -> bool:
        return self.coordinator.power_on

    @property
    def brightness(self) -> int:
        # Map 1..100 -> 1..255
        return max(1, min(255, int(round(self.coordinator.brightness * 2.55))))

    async def async_turn_on(self, **kwargs: Any) -> None:
        if ATTR_BRIGHTNESS in kwargs:
            level = max(1, min(100, int(round(kwargs[ATTR_BRIGHTNESS] / 2.55))))
            await self.coordinator.async_set_brightness(level)
        await self.coordinator.async_set_power(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_power(False)
