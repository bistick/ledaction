"""Config flow and options flow for LED Action (B.K. Light ACT1033/1025/1026)."""

from __future__ import annotations

import json
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    CONF_ADDRESS,
    CONF_BATTERY_ENTITY,
    CONF_HEIGHT,
    CONF_NAME,
    CONF_PAGES_JSON,
    CONF_PANEL_PRESET,
    CONF_POWER_ENTITY,
    CONF_ROTATION,
    CONF_ROTATION_INTERVAL,
    CONF_SOLAR_ENTITY,
    CONF_TEMP_ENTITY,
    CONF_WEATHER_ENTITY,
    CONF_WIDTH,
    DEFAULT_HEIGHT,
    DEFAULT_NAME,
    DEFAULT_ROTATION,
    DEFAULT_ROTATION_INTERVAL,
    DEFAULT_WIDTH,
    DEVICE_NAME_MARKER,
    DOMAIN,
    MAX_ROTATION_INTERVAL,
    MIN_ROTATION_INTERVAL,
    PANEL_PRESETS,
    SERVICE_UUID,
)
from .pages import DEFAULT_PAGES, build_pages_from_quick_options, normalize_pages


def _is_led_action_device(info: BluetoothServiceInfoBleak) -> bool:
    name = (info.name or "").upper()
    if DEVICE_NAME_MARKER in name:
        return True
    service_uuids = [u.lower() for u in (info.service_uuids or [])]
    return SERVICE_UUID in service_uuids


class LedActionConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle config flow for LED Action panels."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovery_info: BluetoothServiceInfoBleak | None = None
        self._discovered_devices: dict[str, str] = {}

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> FlowResult:
        """Handle Bluetooth auto-discovery."""
        await self.async_set_unique_id(discovery_info.address.upper())
        self._abort_if_unique_id_configured()
        self._discovery_info = discovery_info
        display_name = discovery_info.name or f"{DEFAULT_NAME} {discovery_info.address[-5:]}"
        self.context["title_placeholders"] = {"name": display_name}
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Confirm discovered panel and choose dimensions."""
        assert self._discovery_info is not None
        if user_input is not None:
            preset = user_input.get(CONF_PANEL_PRESET, "64x16")
            w, h, _model = PANEL_PRESETS.get(preset, (DEFAULT_WIDTH, DEFAULT_HEIGHT, ""))
            name = user_input.get(CONF_NAME) or self._discovery_info.name or DEFAULT_NAME
            return self.async_create_entry(
                title=name,
                data={
                    CONF_ADDRESS: self._discovery_info.address.upper(),
                    CONF_NAME: name,
                    CONF_PANEL_PRESET: preset,
                    CONF_WIDTH: w,
                    CONF_HEIGHT: h,
                },
                options={
                    CONF_WIDTH: w,
                    CONF_HEIGHT: h,
                    CONF_ROTATION: DEFAULT_ROTATION,
                    CONF_ROTATION_INTERVAL: DEFAULT_ROTATION_INTERVAL,
                },
            )

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_NAME,
                    default=self._discovery_info.name or DEFAULT_NAME,
                ): str,
                vol.Required(CONF_PANEL_PRESET, default="64x16"): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            {"value": "64x16", "label": "ACT1033 / ACT1025 (64×16)"},
                            {"value": "32x32", "label": "ACT1026 (32×32)"},
                        ],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="bluetooth_confirm",
            data_schema=schema,
            description_placeholders={
                "name": self._discovery_info.name or self._discovery_info.address
            },
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle manual setup or picking from discovered BLE panels."""
        errors: dict[str, str] = {}
        if user_input is not None:
            address = user_input[CONF_ADDRESS].strip().upper()
            if len(address) < 12:
                errors["base"] = "invalid_address"
            else:
                await self.async_set_unique_id(address, raise_on_progress=False)
                self._abort_if_unique_id_configured()
                preset = user_input.get(CONF_PANEL_PRESET, "64x16")
                w, h, _model = PANEL_PRESETS.get(preset, (DEFAULT_WIDTH, DEFAULT_HEIGHT, ""))
                name = user_input.get(CONF_NAME) or f"{DEFAULT_NAME} {address[-5:]}"
                return self.async_create_entry(
                    title=name,
                    data={
                        CONF_ADDRESS: address,
                        CONF_NAME: name,
                        CONF_PANEL_PRESET: preset,
                        CONF_WIDTH: w,
                        CONF_HEIGHT: h,
                    },
                    options={
                        CONF_WIDTH: w,
                        CONF_HEIGHT: h,
                        CONF_ROTATION: DEFAULT_ROTATION,
                        CONF_ROTATION_INTERVAL: DEFAULT_ROTATION_INTERVAL,
                    },
                )

        # Find currently visible LED_BLE* panels to offer convenient suggestions
        self._discovered_devices = {}
        for info in async_discovered_service_info(self.hass, connectable=True):
            if _is_led_action_device(info):
                self._discovered_devices[info.address.upper()] = (
                    f"{info.name or 'LED_BLE'} ({info.address.upper()})"
                )

        if self._discovered_devices:
            address_field: Any = vol.In(self._discovered_devices)
        else:
            address_field = str

        schema = vol.Schema(
            {
                vol.Required(CONF_ADDRESS): address_field,
                vol.Optional(CONF_NAME, default=DEFAULT_NAME): str,
                vol.Required(CONF_PANEL_PRESET, default="64x16"): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            {"value": "64x16", "label": "ACT1033 / ACT1025 (64×16)"},
                            {"value": "32x32", "label": "ACT1026 (32×32)"},
                        ],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> LedActionOptionsFlow:
        """Return options flow handler."""
        return LedActionOptionsFlow(config_entry)


class LedActionOptionsFlow(config_entries.OptionsFlow):
    """Allow users to configure dimensions, rotation, and dashboard pages from UI."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        opts = dict(self._entry.options)

        if user_input is not None:
            raw_json = (user_input.get(CONF_PAGES_JSON) or "").strip()
            if raw_json:
                try:
                    parsed = json.loads(raw_json)
                    if not isinstance(parsed, list):
                        raise ValueError("JSON must be a list of page objects")
                    user_input[CONF_PAGES_JSON] = json.dumps(
                        [p.to_dict() for p in normalize_pages(parsed)],
                        ensure_ascii=False,
                        indent=2,
                    )
                except Exception:
                    errors[CONF_PAGES_JSON] = "invalid_pages_json"
            else:
                generated = build_pages_from_quick_options(user_input)
                user_input[CONF_PAGES_JSON] = json.dumps(
                    generated, ensure_ascii=False, indent=2
                )

            if not errors:
                return self.async_create_entry(title="", data=user_input)

        current_json = opts.get(CONF_PAGES_JSON) or json.dumps(
            DEFAULT_PAGES, ensure_ascii=False, indent=2
        )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_WIDTH,
                    default=opts.get(CONF_WIDTH, self._entry.data.get(CONF_WIDTH, DEFAULT_WIDTH)),
                ): vol.All(vol.Coerce(int), vol.In([32, 64])),
                vol.Required(
                    CONF_HEIGHT,
                    default=opts.get(CONF_HEIGHT, self._entry.data.get(CONF_HEIGHT, DEFAULT_HEIGHT)),
                ): vol.All(vol.Coerce(int), vol.In([16, 32])),
                vol.Required(
                    CONF_ROTATION,
                    default=opts.get(CONF_ROTATION, DEFAULT_ROTATION),
                ): vol.All(vol.Coerce(int), vol.In([0, 180])),
                vol.Required(
                    CONF_ROTATION_INTERVAL,
                    default=opts.get(CONF_ROTATION_INTERVAL, DEFAULT_ROTATION_INTERVAL),
                ): vol.All(
                    vol.Coerce(int),
                    vol.Range(min=MIN_ROTATION_INTERVAL, max=MAX_ROTATION_INTERVAL),
                ),
                vol.Optional(
                    CONF_TEMP_ENTITY,
                    default=opts.get(CONF_TEMP_ENTITY, ""),
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(
                    CONF_WEATHER_ENTITY,
                    default=opts.get(CONF_WEATHER_ENTITY, ""),
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="weather")
                ),
                vol.Optional(
                    CONF_SOLAR_ENTITY,
                    default=opts.get(CONF_SOLAR_ENTITY, ""),
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(
                    CONF_POWER_ENTITY,
                    default=opts.get(CONF_POWER_ENTITY, ""),
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(
                    CONF_BATTERY_ENTITY,
                    default=opts.get(CONF_BATTERY_ENTITY, ""),
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(
                    CONF_PAGES_JSON,
                    default=current_json,
                ): selector.TextSelector(
                    selector.TextSelectorConfig(multiline=True)
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
