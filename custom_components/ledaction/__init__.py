"""Home Assistant custom integration for Action B.K. Light ACT1033/1025/1026 panels."""

from __future__ import annotations

import json
import logging
from typing import Any

from .const import (
    CONF_ADDRESS,
    CONF_HEIGHT,
    CONF_NAME,
    CONF_PAGES_JSON,
    CONF_ROTATION,
    CONF_ROTATION_INTERVAL,
    CONF_WIDTH,
    DEFAULT_HEIGHT,
    DEFAULT_NAME,
    DEFAULT_ROTATION,
    DEFAULT_ROTATION_INTERVAL,
    DEFAULT_WIDTH,
    DOMAIN,
    PLATFORMS,
    SERVICE_CLEAR_NOTIFICATION,
    SERVICE_NOTIFY,
    SERVICE_PLAY_ANIMATION,
    SERVICE_SEND_IMAGE,
    SERVICE_SEND_TEXT,
    SERVICE_SET_PAGES,
    SERVICE_SHOW_SENSOR,
)

_LOGGER = logging.getLogger(__name__)


def _parse_pages_from_options(options: dict[str, Any]) -> list[dict[str, Any]] | None:
    raw_json = options.get(CONF_PAGES_JSON)
    if not raw_json:
        return None
    try:
        parsed = json.loads(raw_json)
        return parsed if isinstance(parsed, list) else None
    except Exception:
        return None


def _resolve_target_coordinators(hass: Any, call: Any) -> list[Any]:
    from homeassistant.helpers import device_registry as dr, entity_registry as er

    domain_data: dict[str, Any] = hass.data.get(DOMAIN, {})
    coordinators: list[Any] = [v for v in domain_data.values() if hasattr(v, "async_notify")]
    if not coordinators:
        return []

    target_entry_ids: set[str] = set()
    device_ids = call.data.get("device_id")
    if isinstance(device_ids, str):
        device_ids = [device_ids]
    if device_ids:
        dev_reg = dr.async_get(hass)
        for dev_id in device_ids:
            dev = dev_reg.async_get(dev_id)
            if dev:
                target_entry_ids.update(dev.config_entries)

    entity_ids = call.data.get("entity_id")
    if isinstance(entity_ids, str):
        entity_ids = [entity_ids]
    if entity_ids:
        ent_reg = er.async_get(hass)
        for ent_id in entity_ids:
            ent = ent_reg.async_get(ent_id)
            if ent and ent.config_entry_id:
                target_entry_ids.add(ent.config_entry_id)

    if target_entry_ids:
        return [c for c in coordinators if c.entry_id in target_entry_ids]
    # Convenience fallback: target the first configured panel when omitted
    return [coordinators[0]]


async def _async_register_services(hass: Any) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_NOTIFY):
        return

    async def handle_notify(call: Any) -> None:
        for coord in _resolve_target_coordinators(hass, call):
            await coord.async_notify(
                message=str(call.data["message"]),
                duration=int(call.data.get("duration", 10)),
                icon=call.data.get("icon", "bell"),
                color=str(call.data.get("color", "#FFD700")),
                accent_color=str(call.data.get("accent_color", "#FF4B37")),
                scroll=bool(call.data.get("scroll", False)),
                effect=str(call.data.get("effect", "scroll_left")),
            )

    async def handle_set_pages(call: Any) -> None:
        pages = call.data.get("pages")
        if not isinstance(pages, list):
            raise ValueError("Il campo 'pages' deve essere una lista di pagine.")
        for coord in _resolve_target_coordinators(hass, call):
            await coord.async_set_pages(pages)

    async def handle_show_sensor(call: Any) -> None:
        for coord in _resolve_target_coordinators(hass, call):
            await coord.async_show_custom_sensor(
                label=str(call.data.get("label", "")),
                value=str(call.data["value"]),
                icon=call.data.get("icon", "home"),
                color=str(call.data.get("color", "#00E1FF")),
                duration=call.data.get("duration"),
            )

    async def handle_send_text(call: Any) -> None:
        for coord in _resolve_target_coordinators(hass, call):
            await coord.async_send_text(
                text=str(call.data["text"]),
                color=str(call.data.get("color", "#FFFFFF")),
                background=str(call.data.get("background", "#000000")),
                icon=call.data.get("icon"),
                native_scroll=bool(call.data.get("native_scroll", False)),
                effect=str(call.data.get("effect", "scroll_left")),
            )

    async def handle_send_image(call: Any) -> None:
        for coord in _resolve_target_coordinators(hass, call):
            await coord.async_send_image_file(str(call.data["image_path"]))

    async def handle_clear_notification(call: Any) -> None:
        for coord in _resolve_target_coordinators(hass, call):
            await coord.async_clear_notification()

    async def handle_play_animation(call: Any) -> None:
        for coord in _resolve_target_coordinators(hass, call):
            await coord.async_play_animation(
                animation=str(call.data.get("animation", "fireworks")),
                text=call.data.get("text"),
                duration=int(call.data.get("duration", 20)),
                speed=float(call.data.get("speed", 1.0)),
            )

    hass.services.async_register(DOMAIN, SERVICE_NOTIFY, handle_notify)
    hass.services.async_register(DOMAIN, SERVICE_SET_PAGES, handle_set_pages)
    hass.services.async_register(DOMAIN, SERVICE_SHOW_SENSOR, handle_show_sensor)
    hass.services.async_register(DOMAIN, SERVICE_SEND_TEXT, handle_send_text)
    hass.services.async_register(DOMAIN, SERVICE_SEND_IMAGE, handle_send_image)
    hass.services.async_register(DOMAIN, SERVICE_CLEAR_NOTIFICATION, handle_clear_notification)
    hass.services.async_register(DOMAIN, SERVICE_PLAY_ANIMATION, handle_play_animation)


async def async_setup_entry(hass: Any, entry: Any) -> bool:
    """Set up a LED Action panel from a config entry."""
    from .coordinator import LedActionCoordinator

    opts = dict(entry.options)
    data = dict(entry.data)
    coordinator = LedActionCoordinator(
        hass=hass,
        entry_id=entry.entry_id,
        address=data[CONF_ADDRESS],
        name=data.get(CONF_NAME, DEFAULT_NAME),
        width=int(opts.get(CONF_WIDTH, data.get(CONF_WIDTH, DEFAULT_WIDTH))),
        height=int(opts.get(CONF_HEIGHT, data.get(CONF_HEIGHT, DEFAULT_HEIGHT))),
        rotation=int(opts.get(CONF_ROTATION, DEFAULT_ROTATION)),
        pages=_parse_pages_from_options(opts),
        rotation_interval=int(opts.get(CONF_ROTATION_INTERVAL, DEFAULT_ROTATION_INTERVAL)),
    )

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await _async_register_services(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await coordinator.async_start()

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: Any, entry: Any) -> None:
    """Apply updated options without losing connection."""
    coordinator = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if coordinator is None:
        return
    opts = dict(entry.options)
    coordinator.width = int(opts.get(CONF_WIDTH, coordinator.width))
    coordinator.height = int(opts.get(CONF_HEIGHT, coordinator.height))
    coordinator.rotation = int(opts.get(CONF_ROTATION, coordinator.rotation))
    await coordinator.async_set_rotation_interval(
        int(opts.get(CONF_ROTATION_INTERVAL, coordinator.rotation_interval))
    )
    pages = _parse_pages_from_options(opts)
    if pages is not None:
        await coordinator.async_set_pages(pages)
    else:
        await coordinator.async_refresh_display(force=True)


async def async_unload_entry(hass: Any, entry: Any) -> bool:
    """Unload a config entry cleanly."""
    coordinator = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if coordinator is not None:
        await coordinator.async_stop()
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return bool(unloaded)
