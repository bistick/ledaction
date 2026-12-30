"""Select platform to pin a specific page or run automatic carousel."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import AUTO_PAGE_OPTION, DOMAIN
from .coordinator import LedActionCoordinator
from .entity import LedActionEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: LedActionCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([LedActionPageSelect(coordinator)])


class LedActionPageSelect(LedActionEntity, SelectEntity):
    """Choose active page or 'auto' rotation."""

    _attr_translation_key = "active_page_select"
    _attr_icon = "mdi:view-carousel"

    def __init__(self, coordinator: LedActionCoordinator) -> None:
        super().__init__(coordinator, "page_select")

    @property
    def options(self) -> list[str]:
        return [AUTO_PAGE_OPTION, *[page.name for page in self.coordinator.pages]]

    @property
    def current_option(self) -> str:
        sel = self.coordinator.selected_page
        if sel == AUTO_PAGE_OPTION:
            return AUTO_PAGE_OPTION
        for page in self.coordinator.pages:
            if page.id == sel or page.name == sel:
                return page.name
        return AUTO_PAGE_OPTION

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_select_page(option)
