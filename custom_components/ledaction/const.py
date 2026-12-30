"""Constants for the LED Action (B.K. Light ACT1033/ACT1025/ACT1026) integration."""

from __future__ import annotations

DOMAIN = "ledaction"
DEFAULT_NAME = "Pannello LED Action"
MANUFACTURER = "B.K. Light / Action"
MODEL_64X16 = "ACT1033 / ACT1025 (64×16)"
MODEL_32X32 = "ACT1026 (32×32)"

# BLE GATT UUIDs (verified against Bk-Light-AppBypass & ha-ble-led-pixel-display)
SERVICE_UUID = "0000fa01-0000-1000-8000-00805f9b34fb"
WRITE_UUID = "0000fa02-0000-1000-8000-00805f9b34fb"
NOTIFY_UUID = "0000fa03-0000-1000-8000-00805f9b34fb"
DEVICE_NAME_MARKER = "LED_BLE"

# Panel dimensions
DEFAULT_WIDTH = 64
DEFAULT_HEIGHT = 16
PANEL_PRESETS: dict[str, tuple[int, int, str]] = {
    "64x16": (64, 16, MODEL_64X16),
    "32x32": (32, 32, MODEL_32X32),
}

# Config entry / options keys
CONF_ADDRESS = "address"
CONF_NAME = "name"
CONF_PANEL_PRESET = "panel_preset"
CONF_WIDTH = "width"
CONF_HEIGHT = "height"
CONF_ROTATION = "rotation"
CONF_ROTATION_INTERVAL = "rotation_interval"
CONF_AUTO_ROTATE = "auto_rotate"
CONF_BRIGHTNESS = "brightness"
CONF_PAGES_JSON = "pages_json"
CONF_TEMP_ENTITY = "temp_entity"
CONF_WEATHER_ENTITY = "weather_entity"
CONF_POWER_ENTITY = "power_entity"
CONF_SOLAR_ENTITY = "solar_entity"
CONF_BATTERY_ENTITY = "battery_entity"

# Defaults
DEFAULT_ROTATION = 0
DEFAULT_ROTATION_INTERVAL = 10
MIN_ROTATION_INTERVAL = 3
MAX_ROTATION_INTERVAL = 300
DEFAULT_BRIGHTNESS = 60
DEFAULT_NOTIFY_DURATION = 10
MIN_BRIGHTNESS = 1
MAX_BRIGHTNESS = 100
DEFAULT_BLE_CHUNK_SIZE = 240
MAX_BLE_CHUNK_SIZE = 509
MIN_BLE_CHUNK_SIZE = 20

# Native text scrolling effects (verified type-4 route)
NATIVE_TEXT_EFFECTS: dict[str, int] = {
    "fixed": 0,
    "scroll_left": 1,
    "scroll_right": 2,
    "blinking": 5,
    "breathing": 6,
    "snowflake": 7,
    "laser": 8,
}

# Page types supported by renderer
PAGE_TYPES: tuple[str, ...] = (
    "clock",
    "clock_temp",
    "weather",
    "sensor",
    "dual_sensor",
    "progress",
    "text",
    "alert",
)

AUTO_PAGE_OPTION = "auto"

# Services
SERVICE_NOTIFY = "notify"
SERVICE_SET_PAGES = "set_pages"
SERVICE_SHOW_SENSOR = "show_sensor"
SERVICE_SEND_TEXT = "send_text"
SERVICE_SEND_IMAGE = "send_image"
SERVICE_CLEAR_NOTIFICATION = "clear_notification"
SERVICE_PLAY_ANIMATION = "play_animation"

# Native hardware GIF upload
GIF_WINDOW_SIZE = 12 * 1024
GIF_ACK_TIMEOUT_S = 8.0
ANIMATION_NAMES: tuple[str, ...] = (
    "doorbell",
    "on_air",
    "fireworks",
    "vacuum",
    "window_alert",
    "aurora",
    "matrix",
)

# Platforms
PLATFORMS: tuple[str, ...] = (
    "light",
    "switch",
    "select",
    "number",
    "button",
    "image",
    "sensor",
)

# Storage
STORAGE_VERSION = 1
STORAGE_KEY_PREFIX = "ledaction_state_"

# Timing
STATE_CHANGE_DEBOUNCE_S = 1.5
FRAME_VALIDATION_EVERY = 30
MAX_MISSED_ACKS_BEFORE_RECONNECT = 3
HANDSHAKE_ACK_TIMEOUT_S = 5.0
VERSION_ACK_TIMEOUT_S = 2.0
FRAME_ACK_TIMEOUT_S = 5.0

# Status values for diagnostic sensor
STATUS_CONNECTED = "connected"
STATUS_DISCONNECTED = "disconnected"
STATUS_CONNECTING = "connecting"
STATUS_ERROR = "error"
