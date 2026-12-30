"""Button platform for quick LED Action panel actions."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import LedActionCoordinator
from .entity import LedActionEntity


@dataclass(frozen=True)
class _ButtonDesc:
    key: str
    translation_key: str
    icon: str
    action: Callable[[LedActionCoordinator], Awaitable[None]]


BUTTONS: tuple[_ButtonDesc, ...] = (
    _ButtonDesc("prev_page", "prev_page", "mdi:chevron-left", lambda c: c.async_prev_page()),
    _ButtonDesc("next_page", "next_page", "mdi:chevron-right", lambda c: c.async_next_page()),
    _ButtonDesc("refresh", "refresh_display", "mdi:refresh", lambda c: c.async_refresh_display(force=True)),
    _ButtonDesc("clear_notification", "clear_notification", "mdi:bell-off-outline", lambda c: c.async_clear_notification()),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: LedActionCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([LedActionButton(coordinator, desc) for desc in BUTTONS])


class LedActionButton(LedActionEntity, ButtonEntity):
    """Action button entity for the LED Action panel."""

    def __init__(self, coordinator: LedActionCoordinator, desc: _ButtonDesc) -> None:
        super().__init__(coordinator, desc.key)
        self._desc = desc
        self._attr_translation_key = desc.translation_key
        self._attr_icon = desc.icon

    async def async_press(self) -> None:
        await self._desc.action(self.coordinator)
