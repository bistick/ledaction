"""Resilient async BLE transport for B.K. Light panels.

Works both inside Home Assistant (via ``homeassistant.components.bluetooth`` and
``bleak_retry_connector``, supporting ESPHome Bluetooth Proxies seamlessly) and
in standalone CLI mode (``hass=None``) using Bleak directly.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

from .const import (
    FRAME_ACK_TIMEOUT_S,
    FRAME_VALIDATION_EVERY,
    GIF_ACK_TIMEOUT_S,
    HANDSHAKE_ACK_TIMEOUT_S,
    MAX_MISSED_ACKS_BEFORE_RECONNECT,
    NOTIFY_UUID,
    VERSION_ACK_TIMEOUT_S,
    WRITE_UUID,
)
from .protocol import (
    FRAME_VALIDATION,
    HANDSHAKE_VERSION,
    build_brightness_command,
    build_gif_windows,
    build_handshake_hello,
    build_native_text_payload,
    build_native_text_preamble,
    build_orientation_command,
    build_png_frame,
    build_power_command,
    bytes_to_hex,
    chunk_bytes,
    is_final_ack,
    is_frame_ack,
    is_hello_ack,
    is_version_ack,
    is_window_ack,
    resolve_effect_code,
    safe_chunk_size_for_mtu,
)

_LOGGER = logging.getLogger(__name__)


class LedActionBleError(Exception):
    """Raised when BLE communication with the panel fails."""


class LedActionBleClient:
    """Thread/task-safe async BLE session with persistent notifications."""

    def __init__(
        self,
        address: str,
        name: str = "LED Action",
        hass: Any = None,
        on_disconnect: Callable[[], None] | None = None,
        scan_timeout: float = 8.0,
    ) -> None:
        self._address = address.upper()
        self._name = name
        self._hass = hass
        self._on_disconnect = on_disconnect
        self._scan_timeout = scan_timeout

        self._client: Any = None
        self._connect_lock = asyncio.Lock()
        self._send_lock = asyncio.Lock()

        self._hello_ack = asyncio.Event()
        self._version_ack = asyncio.Event()
        self._frame_ack = asyncio.Event()
        self._window_ack = asyncio.Event()
        self._final_ack = asyncio.Event()

        self._handshake_done = False
        self._frames_since_validation = 0
        self._missed_acks = 0
        self.last_frame_ms: float | None = None
        self.last_error: str | None = None

    @property
    def address(self) -> str:
        """Return normalized MAC address."""
        return self._address

    @property
    def is_connected(self) -> bool:
        """Return True if GATT client is connected and handshake finished."""
        return bool(self._client is not None and self._client.is_connected)

    def _notification_handler(self, _sender: Any, data: bytearray) -> None:
        payload = bytes(data)
        _LOGGER.debug("[%s] NOTIFY %s", self._address, bytes_to_hex(payload))
        if is_hello_ack(payload):
            self._hello_ack.set()
        if is_version_ack(payload):
            self._version_ack.set()
        if is_frame_ack(payload):
            self._frame_ack.set()
        if is_window_ack(payload):
            self._window_ack.set()
        if is_final_ack(payload):
            self._final_ack.set()

    def _handle_disconnected(self, _client: Any) -> None:
        _LOGGER.debug("[%s] BLE link disconnected", self._address)
        self._handshake_done = False
        self._client = None
        if self._on_disconnect is not None:
            try:
                self._on_disconnect()
            except Exception:  # pragma: no cover - defensive callback guard
                _LOGGER.exception("Disconnect callback error")

    async def _resolve_ble_device(self) -> Any:
        if self._hass is not None:
            from homeassistant.components import bluetooth

            device = bluetooth.async_ble_device_from_address(
                self._hass, self._address, connectable=True
            )
            if device is None:
                raise LedActionBleError(
                    f"Dispositivo BLE {self._address} non trovato da Home Assistant "
                    "(verifica portata Bluetooth o Bluetooth Proxy)."
                )
            return device

        from bleak import BleakScanner

        device = await BleakScanner.find_device_by_address(
            self._address, timeout=self._scan_timeout
        )
        if device is None:
            raise LedActionBleError(
                f"Dispositivo BLE {self._address} non trovato durante la scansione."
            )
        return device

    async def _ensure_connected_unlocked(self) -> None:
        if self._client is not None and self._client.is_connected and self._handshake_done:
            return

        async with self._connect_lock:
            if self._client is not None and self._client.is_connected and self._handshake_done:
                return

            if self._client is not None:
                await self._disconnect_unlocked()

            device = await self._resolve_ble_device()
            if self._hass is not None:
                from bleak_retry_connector import (
                    BleakClientWithServiceCache,
                    establish_connection,
                )

                client = await establish_connection(
                    BleakClientWithServiceCache,
                    device,
                    self._name,
                    disconnected_callback=self._handle_disconnected,
                    max_attempts=3,
                )
            else:
                from bleak import BleakClient

                client = BleakClient(
                    device, disconnected_callback=self._handle_disconnected
                )
                await client.connect(timeout=self._scan_timeout)
                try:
                    if hasattr(client, "exchange_mtu"):
                        await client.exchange_mtu(512)
                except Exception:
                    pass

            self._client = client
            self._handshake_done = False
            self._missed_acks = 0

            # Keep a SINGLE persistent notify subscription per connection lifetime
            await client.start_notify(NOTIFY_UUID, self._notification_handler)
            await self._perform_handshake_unlocked()
            self._handshake_done = True
            self.last_error = None

    async def _perform_handshake_unlocked(self) -> None:
        now = datetime.now()
        hello = build_handshake_hello(now.hour, now.minute, now.second)
        self._hello_ack.clear()
        self._version_ack.clear()

        await self._client.write_gatt_char(WRITE_UUID, hello, response=False)
        try:
            await asyncio.wait_for(
                self._hello_ack.wait(), timeout=HANDSHAKE_ACK_TIMEOUT_S
            )
        except TimeoutError as err:
            await self._disconnect_unlocked()
            raise LedActionBleError(
                "Timeout durante l'handshake iniziale (nessun ACK hello dal pannello)."
            ) from err

        await asyncio.sleep(0.15)
        await self._client.write_gatt_char(
            WRITE_UUID, HANDSHAKE_VERSION, response=False
        )
        try:
            await asyncio.wait_for(
                self._version_ack.wait(), timeout=VERSION_ACK_TIMEOUT_S
            )
        except TimeoutError:
            _LOGGER.debug("[%s] Stage-2 version ACK skipped (timeout)", self._address)
        await asyncio.sleep(0.12)

    async def _disconnect_unlocked(self) -> None:
        client = self._client
        self._client = None
        self._handshake_done = False
        if client is None:
            return
        try:
            if client.is_connected:
                try:
                    await client.stop_notify(NOTIFY_UUID)
                except Exception:
                    pass
                await client.disconnect()
        except Exception:
            _LOGGER.debug("[%s] Ignoring error during disconnect", self._address)

    async def async_connect(self) -> None:
        """Connect and run handshake."""
        async with self._send_lock:
            await self._ensure_connected_unlocked()

    async def async_disconnect(self) -> None:
        """Cleanly close the BLE connection."""
        async with self._send_lock:
            await self._disconnect_unlocked()

    async def _write_chunked_unlocked(self, payload: bytes, response: bool) -> None:
        mtu = getattr(self._client, "mtu_size", None)
        chunk_size = safe_chunk_size_for_mtu(mtu)
        for chunk in chunk_bytes(payload, chunk_size):
            await self._client.write_gatt_char(WRITE_UUID, chunk, response=response)

    async def async_send_png(self, png_bytes: bytes) -> float:
        """Send a PNG frame to the panel and return elapsed milliseconds."""
        frame = build_png_frame(png_bytes)
        async with self._send_lock:
            last_err: Exception | None = None
            for attempt in range(2):
                try:
                    await self._ensure_connected_unlocked()
                    t0 = time.monotonic()
                    self._frame_ack.clear()
                    await self._write_chunked_unlocked(frame, response=True)
                    try:
                        await asyncio.wait_for(
                            self._frame_ack.wait(), timeout=FRAME_ACK_TIMEOUT_S
                        )
                    except TimeoutError as err:
                        self._missed_acks += 1
                        if (
                            self._missed_acks >= MAX_MISSED_ACKS_BEFORE_RECONNECT
                            or self._client is None
                            or not self._client.is_connected
                        ):
                            await self._disconnect_unlocked()
                        raise LedActionBleError("Timeout ACK frame dal pannello.") from err

                    self._missed_acks = 0
                    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 1)
                    self.last_frame_ms = elapsed_ms
                    self.last_error = None

                    self._frames_since_validation += 1
                    if self._frames_since_validation >= FRAME_VALIDATION_EVERY:
                        try:
                            await self._client.write_gatt_char(
                                WRITE_UUID, FRAME_VALIDATION, response=False
                            )
                        except Exception:
                            pass
                        self._frames_since_validation = 0

                    return elapsed_ms
                except Exception as err:
                    last_err = err
                    self.last_error = str(err)
                    _LOGGER.debug(
                        "[%s] send_png attempt %d failed: %s",
                        self._address,
                        attempt + 1,
                        err,
                    )
                    if attempt == 0:
                        await self._disconnect_unlocked()
                        await asyncio.sleep(0.5)
            raise LedActionBleError(str(last_err)) from last_err

    async def async_send_gif(self, gif_bytes: bytes, save_slot: int = 0) -> float:
        """Upload an animated GIF using windowed ACK framing and return elapsed ms."""
        windows = build_gif_windows(gif_bytes, save_slot=save_slot)
        async with self._send_lock:
            last_err: Exception | None = None
            for attempt in range(2):
                try:
                    await self._ensure_connected_unlocked()
                    t0 = time.monotonic()
                    self._final_ack.clear()
                    for win in windows:
                        self._window_ack.clear()
                        await self._write_chunked_unlocked(win, response=True)
                        try:
                            await asyncio.wait_for(
                                self._window_ack.wait(), timeout=GIF_ACK_TIMEOUT_S
                            )
                        except TimeoutError as err:
                            self._missed_acks += 1
                            if (
                                self._missed_acks >= MAX_MISSED_ACKS_BEFORE_RECONNECT
                                or self._client is None
                                or not self._client.is_connected
                            ):
                                await self._disconnect_unlocked()
                            raise LedActionBleError(
                                "Timeout ACK finestra GIF dal pannello."
                            ) from err
                    if not self._final_ack.is_set():
                        try:
                            await asyncio.wait_for(
                                self._final_ack.wait(), timeout=GIF_ACK_TIMEOUT_S
                            )
                        except TimeoutError as err:
                            self._missed_acks += 1
                            raise LedActionBleError(
                                "Timeout ACK finale GIF dal pannello."
                            ) from err

                    self._missed_acks = 0
                    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 1)
                    self.last_frame_ms = elapsed_ms
                    self.last_error = None
                    return elapsed_ms
                except Exception as err:
                    last_err = err
                    self.last_error = str(err)
                    _LOGGER.debug(
                        "[%s] send_gif attempt %d failed: %s",
                        self._address,
                        attempt + 1,
                        err,
                    )
                    if attempt == 0:
                        await self._disconnect_unlocked()
                        await asyncio.sleep(0.5)
            raise LedActionBleError(str(last_err)) from last_err

    async def async_set_power(self, on: bool) -> None:
        """Turn panel display on or off."""
        cmd = build_power_command(on)
        async with self._send_lock:
            await self._ensure_connected_unlocked()
            await self._client.write_gatt_char(WRITE_UUID, cmd, response=True)

    async def async_set_brightness(self, level: int) -> None:
        """Set panel hardware brightness (1..100)."""
        cmd = build_brightness_command(level)
        async with self._send_lock:
            await self._ensure_connected_unlocked()
            await self._client.write_gatt_char(WRITE_UUID, cmd, response=True)

    async def async_set_orientation(self, degrees: int) -> None:
        """Set panel hardware orientation (0/90/180/270)."""
        cmd = build_orientation_command(degrees)
        async with self._send_lock:
            await self._ensure_connected_unlocked()
            await self._client.write_gatt_char(WRITE_UUID, cmd, response=True)

    async def async_send_native_text(
        self,
        text: str,
        fg_rgb: tuple[int, int, int] = (255, 255, 255),
        bg_rgb: tuple[int, int, int] = (0, 0, 0),
        effect: str | int = "scroll_left",
        channel: int = 3,
        glyph_fn: Callable[[str], bytes] | None = None,
    ) -> None:
        """Send native firmware scrolling text via the verified type-4 route."""
        if glyph_fn is None:
            from .fonts import render_glyph_8x10

            glyph_fn = render_glyph_8x10

        effect_code = resolve_effect_code(effect)
        preamble = build_native_text_preamble(channel=channel)
        payload = build_native_text_payload(
            text=text,
            fg_rgb=fg_rgb,
            bg_rgb=bg_rgb,
            effect_code=effect_code,
            glyph_fn=glyph_fn,
        )

        async with self._send_lock:
            await self._ensure_connected_unlocked()
            for pkt in preamble:
                await self._client.write_gatt_char(WRITE_UUID, pkt, response=False)
                await asyncio.sleep(0.06)
            for chunk in chunk_bytes(payload, 240):
                await self._client.write_gatt_char(WRITE_UUID, chunk, response=False)
                await asyncio.sleep(0.06)
