"""Unit tests for procedural pixel-art GIF animations and coordinator playback."""

from __future__ import annotations

import asyncio
from datetime import datetime
from io import BytesIO

import pytest
from PIL import Image

from custom_components.ledaction.animations import (
    encode_gif_bytes,
    render_animation_frames,
    render_animation_storyboard,
)
from custom_components.ledaction.const import ANIMATION_NAMES, GIF_WINDOW_SIZE, STATUS_CONNECTED
from custom_components.ledaction.coordinator import LedActionCoordinator


class _FakeGifBleClient:
    def __init__(self) -> None:
        self.is_connected = True
        self.sent_gifs: list[bytes] = []
        self.sent_pngs: list[bytes] = []

    async def async_connect(self) -> None:
        self.is_connected = True

    async def async_disconnect(self) -> None:
        self.is_connected = False

    async def async_send_png(self, png_bytes: bytes) -> float:
        self.sent_pngs.append(png_bytes)
        return 35.0

    async def async_send_gif(self, gif_bytes: bytes, save_slot: int = 0) -> float:
        self.sent_gifs.append(gif_bytes)
        return 120.0


def test_all_animations_64x16_and_32x32() -> None:
    for anim in ANIMATION_NAMES:
        frames, dur_ms = render_animation_frames(anim, text="TEST!", width=64, height=16, speed=1.0)
        assert len(frames) >= 12
        assert 40 <= dur_ms <= 300
        gif_bytes = encode_gif_bytes(frames, duration_ms=dur_ms)
        assert gif_bytes.startswith(b"GIF89a")
        assert len(gif_bytes) < GIF_WINDOW_SIZE * 2, f"{anim} GIF unexpectedly huge: {len(gif_bytes)} B"

        decoded = Image.open(BytesIO(gif_bytes))
        assert decoded.size == (64, 16)
        assert bool(getattr(decoded, "is_animated", False)) is True

        # Ensure 32x32 variant also renders cleanly
        frames_sq, _ = render_animation_frames(anim, text="OK", width=32, height=32, speed=1.5)
        assert len(frames_sq) >= 12
        assert frames_sq[0].size == (32, 32)

    with pytest.raises(ValueError):
        render_animation_frames("nonexistent")


def test_animation_storyboard_generation() -> None:
    sheet = render_animation_storyboard(width=64, height=16, scale=3)
    assert sheet.width > 64 * 4
    assert sheet.height > 16 * len(ANIMATION_NAMES)


def test_coordinator_play_animation_timed_and_sticky() -> None:
    async def _run() -> None:
        mono = [50.0]
        fake_ble = _FakeGifBleClient()
        coord = LedActionCoordinator(
            hass=None,
            entry_id="anim_test",
            address="AA:BB:CC:DD:EE:FF",
            name="Test",
            pages=[{"id": "c1", "name": "Orologio", "type": "clock"}],
            ble_client=fake_ble,
            now_fn=lambda: datetime(2026, 12, 30, 18, 0, 0),
            monotonic_fn=lambda: mono[0],
        )

        # Sticky ON AIR animation (duration=0)
        elapsed = await coord.async_play_animation("on_air", text="ON AIR", duration=0)
        assert elapsed == 120.0
        assert coord.status == STATUS_CONNECTED
        assert len(fake_ble.sent_gifs) == 1
        assert fake_ble.sent_gifs[0].startswith(b"GIF89a")
        assert coord.preview_png is not None and coord.preview_png.startswith(b"\x89PNG")

        # Stays active even after a long time
        mono[0] += 3600.0
        assert await coord.async_tick() is False
        assert coord.active_notification is not None

        # Clear returns to carousel
        await coord.async_clear_notification()
        assert coord.active_notification is None
        assert len(fake_ble.sent_pngs) == 1

        # Timed animation auto-expires
        await coord.async_play_animation("fireworks", text="CIAO!", duration=15)
        assert len(fake_ble.sent_gifs) == 2
        mono[0] += 10.0
        assert await coord.async_tick() is False
        mono[0] += 6.0
        assert await coord.async_tick() is True
        assert coord.active_notification is None
        assert len(fake_ble.sent_pngs) == 2

    asyncio.run(_run())
