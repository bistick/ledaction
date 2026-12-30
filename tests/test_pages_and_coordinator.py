"""Unit tests for page state resolution, carousel rotation, notify interrupts, and dedupe."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from custom_components.ledaction.const import STATUS_CONNECTED
from custom_components.ledaction.coordinator import LedActionCoordinator
from custom_components.ledaction.pages import (
    build_pages_from_quick_options,
    normalize_pages,
    resolve_page_data,
)


@dataclass
class FakeState:
    state: str
    attributes: dict[str, Any]


class FakeStates:
    def __init__(self, mapping: dict[str, FakeState]) -> None:
        self._mapping = mapping

    def get(self, entity_id: str) -> FakeState | None:
        return self._mapping.get(entity_id)


class FakeHass:
    def __init__(self, mapping: dict[str, FakeState]) -> None:
        self.states = FakeStates(mapping)


class FakeBleClient:
    def __init__(self) -> None:
        self.is_connected = True
        self.sent_pngs: list[bytes] = []
        self.sent_texts: list[tuple[str, str]] = []
        self.power_calls: list[bool] = []
        self.brightness_calls: list[int] = []

    async def async_connect(self) -> None:
        self.is_connected = True

    async def async_disconnect(self) -> None:
        self.is_connected = False

    async def async_send_png(self, png_bytes: bytes) -> float:
        self.sent_pngs.append(png_bytes)
        return 42.5

    async def async_set_power(self, on: bool) -> None:
        self.power_calls.append(on)

    async def async_set_brightness(self, level: int) -> None:
        self.brightness_calls.append(level)

    async def async_send_native_text(self, text: str, fg_rgb, bg_rgb, effect="scroll_left", **_kw) -> None:
        self.sent_texts.append((text, str(effect)))


def test_resolve_page_data_and_quick_options() -> None:
    hass = FakeHass(
        {
            "sensor.temp": FakeState("21.44", {"unit_of_measurement": "°C"}),
            "weather.casa": FakeState("partlycloudy", {"temperature": 14.2, "humidity": 67}),
            "sensor.pv": FakeState("3.2", {"unit_of_measurement": "kW"}),
            "sensor.uso": FakeState("0.9", {"unit_of_measurement": "kW"}),
            "sensor.batt": FakeState("78", {"unit_of_measurement": "%"}),
        }
    )

    quick_pages = build_pages_from_quick_options(
        {
            "temp_entity": "sensor.temp",
            "weather_entity": "weather.casa",
            "solar_entity": "sensor.pv",
            "power_entity": "sensor.uso",
            "battery_entity": "sensor.batt",
        }
    )
    pages = normalize_pages(quick_pages)
    assert [p.type for p in pages] == ["clock_temp", "weather", "dual_sensor", "progress"]

    d_temp = resolve_page_data(hass, pages[0], now=datetime(2026, 12, 30, 10, 0))
    assert d_temp["value"] == "21.4°"

    d_weather = resolve_page_data(hass, pages[1])
    assert d_weather["icon"] == "partly_cloudy"
    assert d_weather["value"] == "14°"
    assert d_weather["subtitle"] == "UR 67%"

    d_dual = resolve_page_data(hass, pages[2])
    assert d_dual["value"] == "3.2kW"
    assert d_dual["value2"] == "0.9kW"

    d_batt = resolve_page_data(hass, pages[3])
    assert d_batt["value"] == "78%"


def test_carousel_deduplication_and_notify_interrupt() -> None:
    async def _run() -> None:
        clock_now = [datetime(2026, 12, 30, 12, 0, 0)]
        mono = [100.0]

        hass = FakeHass(
            {
                "sensor.temp": FakeState("20.5", {"unit_of_measurement": "°C"}),
                "sensor.batt": FakeState("80", {"unit_of_measurement": "%"}),
            }
        )
        fake_ble = FakeBleClient()
        coord = LedActionCoordinator(
            hass=hass,
            entry_id="test_entry",
            address="AA:BB:CC:DD:EE:FF",
            name="Test Panel",
            pages=[
                {"id": "p1", "name": "Orologio", "type": "clock"},
                {"id": "p2", "name": "Batteria", "type": "progress", "entity": "sensor.batt", "label": "BATT", "unit": "%"},
            ],
            rotation_interval=10,
            auto_rotate=True,
            ble_client=fake_ble,
            now_fn=lambda: clock_now[0],
            monotonic_fn=lambda: mono[0],
        )

        # Initial push
        pushed = await coord.async_refresh_display(force=False)
        assert pushed is True
        assert coord.status == STATUS_CONNECTED
        assert len(fake_ble.sent_pngs) == 1
        assert coord.preview_png is not None and coord.preview_png.startswith(b"\x89PNG")

        # Duplicate refresh same minute -> deduplicated (no BLE write)
        pushed_dup = await coord.async_refresh_display(force=False)
        assert pushed_dup is False
        assert len(fake_ble.sent_pngs) == 1

        # Advance 10s -> auto-rotate to page 2
        mono[0] += 10.0
        rotated = await coord.async_tick()
        assert rotated is True
        assert coord.current_page.id == "p2"
        assert len(fake_ble.sent_pngs) == 2

        # Send priority notification (PNG mode)
        await coord.async_notify("ALLARME!", duration=5, icon="alert")
        assert coord.active_page_label == "Notifica"
        assert len(fake_ble.sent_pngs) == 3

        # Tick before expiry -> stays on notification
        mono[0] += 3.0
        assert await coord.async_tick() is False
        assert coord.active_page_label == "Notifica"

        # Tick after expiry -> restores carousel page 2
        mono[0] += 3.0
        assert await coord.async_tick() is True
        assert coord.active_notification is None
        assert coord.active_page_label == "Batteria"
        assert len(fake_ble.sent_pngs) == 4

        # Advance clock minute and test native scroll notify
        clock_now[0] += timedelta(minutes=1)
        await coord.async_notify("MESSAGGIO LUNGO!", duration=5, scroll=True, effect="scroll_left")
        assert fake_ble.sent_texts == [("MESSAGGIO LUNGO!", "scroll_left")]

    asyncio.run(_run())
