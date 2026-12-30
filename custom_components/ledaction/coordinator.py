"""Carousel scheduler, priority notification manager, and BLE push coordinator."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .ble_client import LedActionBleClient, LedActionBleError
from .const import (
    AUTO_PAGE_OPTION,
    DEFAULT_BRIGHTNESS,
    DEFAULT_HEIGHT,
    DEFAULT_NOTIFY_DURATION,
    DEFAULT_ROTATION,
    DEFAULT_ROTATION_INTERVAL,
    DEFAULT_WIDTH,
    STATE_CHANGE_DEBOUNCE_S,
    STATUS_CONNECTED,
    STATUS_CONNECTING,
    STATUS_DISCONNECTED,
    STATUS_ERROR,
    STORAGE_KEY_PREFIX,
    STORAGE_VERSION,
)
from .pages import PageConfig, normalize_pages, resolve_page_data
from .renderer import (
    image_digest,
    image_to_png_bytes,
    parse_color,
    render_led_preview_png,
    render_page,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class ActiveNotification:
    """Temporary high-priority overlay displayed over the carousel."""

    text: str
    icon: str | None
    color: str
    accent_color: str
    expires_at: float
    use_native_scroll: bool = False
    effect: str = "scroll_left"


class LedActionCoordinator:
    """Coordinates page rendering, carousel timing, notifications, and BLE I/O."""

    def __init__(
        self,
        hass: Any,
        entry_id: str,
        address: str,
        name: str,
        width: int = DEFAULT_WIDTH,
        height: int = DEFAULT_HEIGHT,
        rotation: int = DEFAULT_ROTATION,
        pages: list[dict[str, Any]] | None = None,
        rotation_interval: int = DEFAULT_ROTATION_INTERVAL,
        auto_rotate: bool = True,
        brightness: int = DEFAULT_BRIGHTNESS,
        ble_client: LedActionBleClient | None = None,
        now_fn: Callable[[], datetime] | None = None,
        monotonic_fn: Callable[[], float] | None = None,
    ) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.address = address.upper()
        self.name = name
        self.width = width
        self.height = height
        self.rotation = rotation
        self.rotation_interval = max(3, int(rotation_interval))
        self.auto_rotate = bool(auto_rotate)
        self.brightness = max(1, min(100, int(brightness)))
        self.power_on = True

        self.pages: list[PageConfig] = normalize_pages(pages)
        self.selected_page: str = AUTO_PAGE_OPTION
        self._page_index = 0
        self._last_rotate_ts: float = 0.0
        self._last_frame_hash: str | None = None
        self._custom_override_active = False

        self.active_notification: ActiveNotification | None = None
        self.status: str = STATUS_DISCONNECTED
        self.last_error: str | None = None
        self.last_frame_ms: float | None = None
        self.preview_png: bytes | None = None
        self.preview_updated_at: datetime | None = None

        self._now_fn = now_fn or datetime.now
        self._monotonic_fn = monotonic_fn or time.monotonic
        self._listeners: list[Callable[[], None]] = []
        self._ticker_task: asyncio.Task[None] | None = None
        self._debounce_handle: asyncio.TimerHandle | None = None
        self._unsub_state_listener: Callable[[], None] | None = None
        self._store: Any = None
        self._stopped = False

        self.client = ble_client or LedActionBleClient(
            address=self.address,
            name=self.name,
            hass=self.hass,
            on_disconnect=self._on_ble_disconnect,
        )

    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Register an entity update callback and return an unsubscribe function."""
        self._listeners.append(listener)

        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    def _notify_listeners(self) -> None:
        for listener in list(self._listeners):
            try:
                listener()
            except Exception:  # pragma: no cover - defensive
                _LOGGER.exception("Coordinator listener failed")

    def _on_ble_disconnect(self) -> None:
        if self.status == STATUS_CONNECTED:
            self.status = STATUS_DISCONNECTED
        self._notify_listeners()

    @property
    def current_page(self) -> PageConfig:
        """Return the currently displayed PageConfig."""
        if self.selected_page != AUTO_PAGE_OPTION:
            for page in self.pages:
                if page.id == self.selected_page or page.name == self.selected_page:
                    return page
        if not self.pages:
            self.pages = normalize_pages(None)
        idx = self._page_index % len(self.pages)
        return self.pages[idx]

    @property
    def active_page_label(self) -> str:
        """Human-friendly active page label for diagnostic sensor."""
        if self.active_notification is not None:
            return "Notifica"
        if self._custom_override_active:
            return "Personalizzato"
        return self.current_page.name

    async def async_load_stored_state(self) -> None:
        """Load persisted runtime pages/settings from HA storage if available."""
        if self.hass is None:
            return
        try:
            from homeassistant.helpers.storage import Store

            self._store = Store(
                self.hass, STORAGE_VERSION, f"{STORAGE_KEY_PREFIX}{self.entry_id}"
            )
            data = await self._store.async_load()
        except Exception:
            return
        if not isinstance(data, dict):
            return
        if isinstance(data.get("pages"), list) and data["pages"]:
            self.pages = normalize_pages(data["pages"])
        if "auto_rotate" in data:
            self.auto_rotate = bool(data["auto_rotate"])
        if "rotation_interval" in data:
            self.rotation_interval = max(3, int(data["rotation_interval"]))
        if "brightness" in data:
            self.brightness = max(1, min(100, int(data["brightness"])))
        if "selected_page" in data:
            self.selected_page = str(data["selected_page"])

    async def _async_save_stored_state(self) -> None:
        if self._store is None:
            return
        try:
            await self._store.async_save(
                {
                    "pages": [p.to_dict() for p in self.pages],
                    "auto_rotate": self.auto_rotate,
                    "rotation_interval": self.rotation_interval,
                    "brightness": self.brightness,
                    "selected_page": self.selected_page,
                }
            )
        except Exception:  # pragma: no cover - defensive
            _LOGGER.debug("Failed to persist ledaction state")

    def _subscribe_state_changes(self) -> None:
        if self._unsub_state_listener is not None:
            self._unsub_state_listener()
            self._unsub_state_listener = None
        if self.hass is None:
            return
        tracked: set[str] = set()
        for page in self.pages:
            tracked.update(page.referenced_entities())
        if not tracked:
            return
        try:
            from homeassistant.helpers.event import async_track_state_change_event

            self._unsub_state_listener = async_track_state_change_event(
                self.hass, sorted(tracked), self._handle_entity_state_change
            )
        except Exception:
            _LOGGER.debug("Unable to subscribe to HA state changes")

    def _handle_entity_state_change(self, event: Any) -> None:
        entity_id = getattr(event, "data", {}).get("entity_id")
        if entity_id not in self.current_page.referenced_entities():
            return
        if self._debounce_handle is not None:
            self._debounce_handle.cancel()
        loop = asyncio.get_running_loop()
        self._debounce_handle = loop.call_later(
            STATE_CHANGE_DEBOUNCE_S,
            lambda: asyncio.create_task(self.async_refresh_display(force=False)),
        )

    async def async_start(self) -> None:
        """Start background scheduler and initial render."""
        self._stopped = False
        await self.async_load_stored_state()
        self._last_rotate_ts = self._monotonic_fn()
        self._subscribe_state_changes()
        await self.async_refresh_display(force=True)
        self._ticker_task = asyncio.create_task(self._run_ticker())

    async def async_stop(self) -> None:
        """Stop background task and cleanly disconnect BLE."""
        self._stopped = True
        if self._debounce_handle is not None:
            self._debounce_handle.cancel()
            self._debounce_handle = None
        if self._unsub_state_listener is not None:
            self._unsub_state_listener()
            self._unsub_state_listener = None
        if self._ticker_task is not None:
            self._ticker_task.cancel()
            try:
                await self._ticker_task
            except asyncio.CancelledError:
                pass
            self._ticker_task = None
        await self.client.async_disconnect()

    async def _run_ticker(self) -> None:
        while not self._stopped:
            await asyncio.sleep(1.0)
            try:
                await self.async_tick()
            except asyncio.CancelledError:
                raise
            except Exception as err:  # pragma: no cover - keep ticker alive
                _LOGGER.debug("[%s] Ticker error: %s", self.address, err)

    async def async_tick(self) -> bool:
        """Advance scheduler by one tick. Returns True if a new frame was pushed."""
        now_ts = self._monotonic_fn()

        # Check notification expiration
        if self.active_notification is not None:
            if now_ts >= self.active_notification.expires_at:
                self.active_notification = None
                self._custom_override_active = False
                self._last_rotate_ts = now_ts
                return await self.async_refresh_display(force=True)
            return False

        if not self.power_on or self._custom_override_active:
            return False

        # Auto-rotate carousel if enabled and no manual page lock
        page = self.current_page
        interval = page.duration if page.duration else self.rotation_interval
        if (
            self.auto_rotate
            and self.selected_page == AUTO_PAGE_OPTION
            and len(self.pages) > 1
            and (now_ts - self._last_rotate_ts) >= interval
        ):
            self._page_index = (self._page_index + 1) % len(self.pages)
            self._last_rotate_ts = now_ts
            return await self.async_refresh_display(force=False)

        # Refresh clock pages automatically when the rendered minute/second changes
        if self.current_page.type in ("clock", "clock_temp"):
            return await self.async_refresh_display(force=False)

        return False

    async def async_refresh_display(self, force: bool = False) -> bool:
        """Render the current page or notification and push to panel if changed."""
        if self.active_notification is not None:
            notif = self.active_notification
            img = render_page(
                "alert",
                {
                    "text": notif.text,
                    "icon": notif.icon,
                    "color": notif.color,
                    "accent_color": notif.accent_color,
                },
                width=self.width,
                height=self.height,
                rotation=self.rotation,
            )
            return await self._push_image(img, force=force)

        if not self.power_on:
            return False

        page = self.current_page
        data = resolve_page_data(self.hass, page, now=self._now_fn())
        img = render_page(
            page.type,
            data,
            width=self.width,
            height=self.height,
            rotation=self.rotation,
        )
        return await self._push_image(img, force=force)

    async def _push_image(self, img: Any, force: bool = False) -> bool:
        digest = image_digest(img)
        if not force and digest == self._last_frame_hash:
            return False

        self.preview_png = render_led_preview_png(img, scale=10)
        self.preview_updated_at = self._now_fn()
        self._last_frame_hash = digest
        self._notify_listeners()

        png_bytes = image_to_png_bytes(img)
        try:
            if not self.client.is_connected:
                self.status = STATUS_CONNECTING
                self._notify_listeners()
            elapsed = await self.client.async_send_png(png_bytes)
            self.last_frame_ms = elapsed
            self.last_error = None
            self.status = STATUS_CONNECTED
            self._notify_listeners()
            return True
        except LedActionBleError as err:
            self.last_error = str(err)
            self.status = STATUS_ERROR
            _LOGGER.warning("[%s] Errore invio frame al pannello: %s", self.address, err)
            self._notify_listeners()
            return False

    async def async_set_power(self, on: bool) -> None:
        """Turn panel on or off."""
        self.power_on = bool(on)
        try:
            await self.client.async_set_power(self.power_on)
            self.status = STATUS_CONNECTED
            self.last_error = None
            if self.power_on:
                await self.async_refresh_display(force=True)
        except LedActionBleError as err:
            self.last_error = str(err)
            self.status = STATUS_ERROR
        self._notify_listeners()

    async def async_set_brightness(self, level: int) -> None:
        """Set panel brightness (1..100)."""
        self.brightness = max(1, min(100, int(level)))
        try:
            await self.client.async_set_brightness(self.brightness)
            self.status = STATUS_CONNECTED
            self.last_error = None
        except LedActionBleError as err:
            self.last_error = str(err)
            self.status = STATUS_ERROR
        await self._async_save_stored_state()
        self._notify_listeners()

    async def async_set_auto_rotate(self, enabled: bool) -> None:
        """Enable or disable automatic carousel rotation."""
        self.auto_rotate = bool(enabled)
        self._last_rotate_ts = self._monotonic_fn()
        await self._async_save_stored_state()
        self._notify_listeners()

    async def async_set_rotation_interval(self, seconds: int) -> None:
        """Set carousel page rotation interval."""
        self.rotation_interval = max(3, min(300, int(seconds)))
        self._last_rotate_ts = self._monotonic_fn()
        await self._async_save_stored_state()
        self._notify_listeners()

    async def async_select_page(self, option: str) -> None:
        """Lock display to a specific page or return to ``auto`` carousel."""
        self.selected_page = option
        self._custom_override_active = False
        self.active_notification = None
        self._last_rotate_ts = self._monotonic_fn()
        if option != AUTO_PAGE_OPTION:
            for idx, page in enumerate(self.pages):
                if page.id == option or page.name == option:
                    self._page_index = idx
                    break
        await self._async_save_stored_state()
        await self.async_refresh_display(force=True)

    async def async_next_page(self) -> None:
        """Advance to the next page immediately."""
        if not self.pages:
            return
        self.active_notification = None
        self._custom_override_active = False
        self.selected_page = AUTO_PAGE_OPTION
        self._page_index = (self._page_index + 1) % len(self.pages)
        self._last_rotate_ts = self._monotonic_fn()
        await self.async_refresh_display(force=True)

    async def async_prev_page(self) -> None:
        """Go back to the previous page immediately."""
        if not self.pages:
            return
        self.active_notification = None
        self._custom_override_active = False
        self.selected_page = AUTO_PAGE_OPTION
        self._page_index = (self._page_index - 1) % len(self.pages)
        self._last_rotate_ts = self._monotonic_fn()
        await self.async_refresh_display(force=True)

    async def async_set_pages(self, raw_pages: list[dict[str, Any]]) -> None:
        """Replace carousel pages and persist to storage."""
        self.pages = normalize_pages(raw_pages)
        self._page_index = 0
        self.selected_page = AUTO_PAGE_OPTION
        self._custom_override_active = False
        self._last_rotate_ts = self._monotonic_fn()
        self._subscribe_state_changes()
        await self._async_save_stored_state()
        await self.async_refresh_display(force=True)

    async def async_notify(
        self,
        message: str,
        duration: int = DEFAULT_NOTIFY_DURATION,
        icon: str | None = "bell",
        color: str = "#FFD700",
        accent_color: str = "#FF4B37",
        scroll: bool = False,
        effect: str = "scroll_left",
    ) -> None:
        """Temporarily show a priority alert message, then resume carousel."""
        now_ts = self._monotonic_fn()
        self.active_notification = ActiveNotification(
            text=message,
            icon=icon,
            color=color,
            accent_color=accent_color,
            expires_at=now_ts + max(1, int(duration)),
            use_native_scroll=bool(scroll),
            effect=effect,
        )
        if scroll:
            preview_img = render_page(
                "alert",
                {"text": message, "icon": icon, "color": color, "accent_color": accent_color},
                width=self.width,
                height=self.height,
                rotation=self.rotation,
            )
            self.preview_png = render_led_preview_png(preview_img, scale=10)
            self.preview_updated_at = self._now_fn()
            self._last_frame_hash = None
            try:
                await self.client.async_send_native_text(
                    text=message,
                    fg_rgb=parse_color(color, (255, 215, 0)),
                    bg_rgb=(0, 0, 0),
                    effect=effect,
                )
                self.status = STATUS_CONNECTED
                self.last_error = None
            except LedActionBleError as err:
                self.last_error = str(err)
                self.status = STATUS_ERROR
            self._notify_listeners()
        else:
            await self.async_refresh_display(force=True)

    async def async_clear_notification(self) -> None:
        """Dismiss any active notification and return to the carousel."""
        self.active_notification = None
        self._custom_override_active = False
        self._last_rotate_ts = self._monotonic_fn()
        await self.async_refresh_display(force=True)

    async def async_show_custom_sensor(
        self,
        label: str,
        value: str,
        icon: str | None = "home",
        color: str = "#00E1FF",
        duration: int | None = None,
    ) -> None:
        """Display an ad-hoc sensor card."""
        if duration and duration > 0:
            await self.async_notify(
                message=f"{label} {value}".strip(),
                duration=duration,
                icon=icon,
                color=color,
                accent_color=color,
                scroll=False,
            )
            return
        self._custom_override_active = True
        img = render_page(
            "sensor",
            {"label": label, "value": value, "icon": icon, "color": color},
            width=self.width,
            height=self.height,
            rotation=self.rotation,
        )
        await self._push_image(img, force=True)

    async def async_send_text(
        self,
        text: str,
        color: str = "#FFFFFF",
        background: str = "#000000",
        icon: str | None = None,
        native_scroll: bool = False,
        effect: str = "scroll_left",
    ) -> None:
        """Send free text either as crisp rendered PNG or native hardware scroll."""
        self.active_notification = None
        self._custom_override_active = True
        if native_scroll:
            img = render_page(
                "text",
                {"text": text, "icon": icon, "color": color, "background": background},
                width=self.width,
                height=self.height,
                rotation=self.rotation,
            )
            self.preview_png = render_led_preview_png(img, scale=10)
            self.preview_updated_at = self._now_fn()
            self._last_frame_hash = None
            try:
                await self.client.async_send_native_text(
                    text=text,
                    fg_rgb=parse_color(color, (255, 255, 255)),
                    bg_rgb=parse_color(background, (0, 0, 0)),
                    effect=effect,
                )
                self.status = STATUS_CONNECTED
                self.last_error = None
            except LedActionBleError as err:
                self.last_error = str(err)
                self.status = STATUS_ERROR
            self._notify_listeners()
            return

        img = render_page(
            "text",
            {"text": text, "icon": icon, "color": color, "background": background},
            width=self.width,
            height=self.height,
            rotation=self.rotation,
        )
        await self._push_image(img, force=True)

    async def async_play_animation(
        self,
        animation: str,
        text: str | None = None,
        duration: int = 20,
        speed: float = 1.0,
    ) -> float | None:
        """Render and stream a native hardware animated GIF scene to the panel.

        Passing ``duration=0`` makes the animation sticky until cleared via
        ``async_clear_notification`` or a manual page change (ideal for ON AIR).
        """
        from .animations import encode_gif_bytes, render_animation_frames

        def _build() -> tuple[bytes, Any]:
            frames, dur_ms = render_animation_frames(
                animation=animation,
                text=text,
                width=self.width,
                height=self.height,
                speed=speed,
            )
            if self.rotation % 360:
                frames = [f.rotate(self.rotation % 360, expand=False) for f in frames]
            gif_data = encode_gif_bytes(frames, duration_ms=dur_ms)
            keyframe = frames[len(frames) // 2]
            return gif_data, keyframe

        gif_bytes, keyframe = await asyncio.to_thread(_build)
        now_ts = self._monotonic_fn()
        dur_int = int(duration)
        expires = float("inf") if dur_int <= 0 else now_ts + dur_int
        self.active_notification = ActiveNotification(
            text=text or animation.upper(),
            icon=None,
            color="#FFFFFF",
            accent_color="#FF4B37",
            expires_at=expires,
            use_native_scroll=False,
            effect=f"animation:{animation}",
        )
        self.preview_png = render_led_preview_png(keyframe, scale=10)
        self.preview_updated_at = self._now_fn()
        self._last_frame_hash = None
        self._notify_listeners()

        try:
            if not self.client.is_connected:
                self.status = STATUS_CONNECTING
                self._notify_listeners()
            elapsed = await self.client.async_send_gif(gif_bytes)
            self.last_frame_ms = elapsed
            self.last_error = None
            self.status = STATUS_CONNECTED
            self._notify_listeners()
            return elapsed
        except LedActionBleError as err:
            self.last_error = str(err)
            self.status = STATUS_ERROR
            _LOGGER.warning("[%s] Errore invio animazione GIF: %s", self.address, err)
            self._notify_listeners()
            return None

    async def async_send_image_file(self, image_path: str) -> None:
        """Load an image or animated GIF file, fit to panel dimensions, and send over BLE."""
        from PIL import Image, ImageOps, ImageSequence

        from .animations import encode_gif_bytes

        def _load() -> tuple[bool, Any, int]:
            with Image.open(image_path) as raw:
                is_anim = bool(getattr(raw, "is_animated", False))
                if is_anim:
                    frames: list[Any] = []
                    dur_ms = int(raw.info.get("duration") or 90)
                    for fr in ImageSequence.Iterator(raw):
                        fitted = ImageOps.fit(
                            fr.convert("RGB"),
                            (self.width, self.height),
                            method=Image.Resampling.NEAREST,
                        )
                        if self.rotation % 360:
                            fitted = fitted.rotate(self.rotation % 360, expand=False)
                        frames.append(fitted)
                    return True, frames, dur_ms
                rgb = raw.convert("RGB")
                fitted = ImageOps.fit(
                    rgb,
                    (self.width, self.height),
                    method=Image.Resampling.NEAREST,
                )
                if self.rotation % 360:
                    fitted = fitted.rotate(self.rotation % 360, expand=False)
                return False, fitted, 0

        is_anim, payload, dur_ms = await asyncio.to_thread(_load)
        self.active_notification = None
        self._custom_override_active = True
        if is_anim:
            gif_bytes = await asyncio.to_thread(encode_gif_bytes, payload, dur_ms)
            self.preview_png = render_led_preview_png(payload[0], scale=10)
            self.preview_updated_at = self._now_fn()
            self._last_frame_hash = None
            try:
                elapsed = await self.client.async_send_gif(gif_bytes)
                self.last_frame_ms = elapsed
                self.status = STATUS_CONNECTED
                self.last_error = None
            except LedActionBleError as err:
                self.last_error = str(err)
                self.status = STATUS_ERROR
            self._notify_listeners()
            return
        await self._push_image(payload, force=True)
