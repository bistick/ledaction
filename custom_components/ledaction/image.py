"""Image platform exposing a live upscaled LED-matrix preview PNG."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.image import ImageEntity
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
    async_add_entities([LedActionPreviewImage(hass, coordinator)])


class LedActionPreviewImage(LedActionEntity, ImageEntity):
    """Shows the exact frame currently rendered for the LED matrix."""

    _attr_translation_key = "display_preview"
    _attr_content_type = "image/png"
    _attr_icon = "mdi:led-strip-variant"

    def __init__(self, hass: HomeAssistant, coordinator: LedActionCoordinator) -> None:
        ImageEntity.__init__(self, hass)
        LedActionEntity.__init__(self, coordinator, "preview")

    @property
    def image_last_updated(self) -> datetime | None:
        return self.coordinator.preview_updated_at

    async def async_image(self) -> bytes | None:
        return self.coordinator.preview_png
