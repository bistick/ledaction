"""Pure-Python BLE protocol builders and ACK matchers for B.K. Light panels.

Verified against:
- Pupariaa/Bk-Light-AppBypass (ACT1025 64x16, ACT1026 32x32)
- DigitalRebelSVK/bklight-esp32-clock (ACT1033/ACT1025 64x16)
- sphings79/ha-ble-led-pixel-display (iPixel / B.K. Light panels)

This module intentionally has zero Home Assistant or Bleak dependencies so it
can be unit-tested and reused directly by standalone CLI scripts.
"""

from __future__ import annotations

import zlib
from collections.abc import Callable

from .const import (
    DEFAULT_BLE_CHUNK_SIZE,
    GIF_WINDOW_SIZE,
    MAX_BLE_CHUNK_SIZE,
    MIN_BLE_CHUNK_SIZE,
    NATIVE_TEXT_EFFECTS,
)

# Fixed protocol commands
HANDSHAKE_VERSION = bytes.fromhex("04 00 05 80")
FRAME_VALIDATION = bytes.fromhex("05 00 00 01 00")
NATIVE_TEXT_OPEN = bytes.fromhex("05 00 12 80 07")

ORIENTATION_VALUES: dict[int, int] = {
    0: 0,
    90: 1,
    180: 2,
    270: 3,
}

NATIVE_TYPE4_ROUTE_MARKER = 0x65


def bytes_to_hex(data: bytes) -> str:
    """Format bytes as dash-separated uppercase hex for logs."""
    return "-".join(f"{value:02X}" for value in data)


def build_handshake_hello(
    hour: int = 14,
    minute: int = 6,
    second: int = 50,
) -> bytes:
    """Build the initial clock/hello handshake packet.

    Format: ``08 00 01 80 HH MM SS 00``
    """
    return bytes(
        [
            0x08,
            0x00,
            0x01,
            0x80,
            hour & 0xFF,
            minute & 0xFF,
            second & 0xFF,
            0x00,
        ]
    )


def is_hello_ack(data: bytes | bytearray) -> bool:
    """Match stage-1 hello ACK using prefix/opcode check.

    Avoids strict full-frame equality failures (Bk-Light-AppBypass Issue #14),
    where different Action hardware batches vary byte index 8 (e.g. ``00`` vs
    ``08``) or length (ACT1025 11-byte vs ACT1026 12-byte responses).
    """
    return len(data) >= 4 and data[2] == 0x01 and data[3] == 0x80


def is_version_ack(data: bytes | bytearray) -> bool:
    """Match stage-2 optional firmware version ACK."""
    return len(data) >= 4 and data[2] == 0x05 and data[3] == 0x80


def is_frame_ack(data: bytes | bytearray) -> bool:
    """Match PNG frame acknowledgement (``05 00 02 00 03``)."""
    return len(data) >= 3 and data[0] == 0x05 and data[2] == 0x02


def is_window_ack(data: bytes | bytearray) -> bool:
    """Match windowed GIF/image upload ACK (``05 xx xx xx <0|1|3>``)."""
    return len(data) >= 5 and data[0] == 0x05 and data[4] in (0, 1, 3)


def is_final_ack(data: bytes | bytearray) -> bool:
    """Match final upload completion ACK (``05 xx xx xx 03``)."""
    return len(data) >= 5 and data[0] == 0x05 and data[4] == 3


def build_gif_windows(gif_bytes: bytes, save_slot: int = 0) -> list[bytes]:
    """Split raw animated GIF bytes into windowed BLE frames.

    Verified against ``lucagoc/pypixelcolor`` (``send_image.py``):
    - Window size: 12288 bytes (12 KiB)
    - Header: ``03 00 <00|02>`` + size(u32 LE) + crc32(u32 LE) + ``02 <slot>``
    - Prefix: ``(2 + len(header + chunk))`` as u16 LE
    """
    if not gif_bytes:
        raise ValueError("gif_bytes must not be empty")
    size_bytes = len(gif_bytes).to_bytes(4, "little")
    crc_bytes = (zlib.crc32(gif_bytes) & 0xFFFFFFFF).to_bytes(4, "little")
    slot_byte = save_slot & 0xFF

    windows: list[bytes] = []
    pos = 0
    window_index = 0
    while pos < len(gif_bytes):
        window_end = min(pos + GIF_WINDOW_SIZE, len(gif_bytes))
        chunk = gif_bytes[pos:window_end]
        option = 0x00 if window_index == 0 else 0x02
        header = bytes([0x03, 0x00, option]) + size_bytes + crc_bytes + bytes([0x02, slot_byte])
        frame = header + chunk
        prefix = (2 + len(frame)).to_bytes(2, "little")
        windows.append(prefix + frame)
        window_index += 1
        pos = window_end
    return windows


def build_power_command(on: bool) -> bytes:
    """Build power control command: ``05 00 07 01 <0|1>``."""
    return bytes([0x05, 0x00, 0x07, 0x01, 1 if on else 0])


def build_brightness_command(level: int) -> bytes:
    """Build brightness command (1..100): ``05 00 04 80 <level>``."""
    if not isinstance(level, int) or isinstance(level, bool):
        raise ValueError(f"Brightness must be an integer between 1 and 100, got {level!r}")
    if level < 1 or level > 100:
        raise ValueError(f"Brightness must be between 1 and 100, got {level}")
    return bytes([0x05, 0x00, 0x04, 0x80, level])


def build_orientation_command(degrees: int) -> bytes:
    """Build hardware orientation command (0/90/180/270)."""
    if degrees not in ORIENTATION_VALUES:
        raise ValueError(
            f"Orientation must be one of {tuple(ORIENTATION_VALUES)}, got {degrees!r}"
        )
    return bytes([0x05, 0x00, 0x06, 0x80, ORIENTATION_VALUES[degrees]])


def build_png_frame(png_bytes: bytes) -> bytes:
    """Wrap raw PNG bytes in the B.K. Light image frame envelope.

    Envelope:
    - bytes 0..1: total_length (len(png) + 15), little-endian uint16
    - bytes 2..4: ``02 00 00``
    - bytes 5..8: data_length (len(png)), little-endian uint32
    - bytes 9..12: CRC32(png_bytes), little-endian uint32
    - bytes 13..14: ``00 65``
    - bytes 15..: png_bytes
    """
    if not png_bytes:
        raise ValueError("png_bytes must not be empty")
    data_length = len(png_bytes)
    total_length = data_length + 15
    if total_length > 0xFFFF:
        raise ValueError(
            f"PNG frame too large for 16-bit envelope ({total_length} > 65535 bytes)"
        )
    crc = zlib.crc32(png_bytes) & 0xFFFFFFFF
    frame = bytearray()
    frame.extend(total_length.to_bytes(2, "little"))
    frame.extend(b"\x02\x00\x00")
    frame.extend(data_length.to_bytes(4, "little"))
    frame.extend(crc.to_bytes(4, "little"))
    frame.extend(b"\x00\x65")
    frame.extend(png_bytes)
    return bytes(frame)


def safe_chunk_size_for_mtu(mtu: int | None) -> int:
    """Compute a safe GATT write chunk size for direct BLE and ESPHome proxies."""
    if not mtu or mtu <= 3:
        return DEFAULT_BLE_CHUNK_SIZE
    return max(MIN_BLE_CHUNK_SIZE, min(MAX_BLE_CHUNK_SIZE, mtu - 3))


def chunk_bytes(data: bytes, chunk_size: int = DEFAULT_BLE_CHUNK_SIZE) -> list[bytes]:
    """Split a payload into consecutive chunks of at most ``chunk_size`` bytes."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    return [data[i : i + chunk_size] for i in range(0, len(data), chunk_size)]


def reverse_bits_byte(value: int) -> int:
    """Reverse bit order of an 8-bit integer (panel-native glyph rows are mirrored)."""
    v = value & 0xFF
    out = 0
    for _ in range(8):
        out = (out << 1) | (v & 1)
        v >>= 1
    return out


def build_native_text_preamble(channel: int = 3) -> list[bytes]:
    """Build the two command packets sent before a native type-4 text payload."""
    return [
        NATIVE_TEXT_OPEN,
        bytes([0x07, 0x00, 0x08, 0x80, 0x01, 0x00, channel & 0xFF]),
    ]


def resolve_effect_code(effect: str | int) -> int:
    """Resolve an effect name or integer code into a verified protocol code."""
    if isinstance(effect, int) and not isinstance(effect, bool):
        if effect not in NATIVE_TEXT_EFFECTS.values():
            raise ValueError(f"Unsupported native text effect code: {effect}")
        return effect
    key = str(effect).strip().lower().replace("-", "_").replace(" ", "_")
    if key not in NATIVE_TEXT_EFFECTS:
        raise ValueError(
            f"Unsupported native text effect {effect!r}. "
            f"Valid options: {tuple(NATIVE_TEXT_EFFECTS)}"
        )
    return NATIVE_TEXT_EFFECTS[key]


def build_native_text_record_body(
    text: str,
    fg_rgb: tuple[int, int, int],
    bg_rgb: tuple[int, int, int],
    effect_code: int,
    glyph_fn: Callable[[str], bytes],
) -> bytes:
    """Build the ``totalData`` record body for native type-4 scrolling text.

    Layout (exact length = ``20 * len(text) + 14`` bytes):
    - byte 0: character count (1..255)
    - byte 1: ``0x00``
    - bytes 2..3: ``0x01 0x01``
    - byte 4: effect code
    - bytes 5..6: ``0x50 0x00`` (default speed)
    - bytes 7..20: ``fg(3) + bg(3) + 00 00 + fg(3) + bg(3)``
    - glyph 0: ``mirrored_glyph(10) + sep(4 if len > 1 else 3)``
    - glyph i>=1: ``fg(3) + bg(3) + mirrored_glyph(10) + sep(4 if i < len-1 else 3)``
    """
    normalized = text if text else " "
    if len(normalized) > 0xFF:
        raise ValueError(
            f"Native type-4 text route supports at most 255 characters, got {len(normalized)}"
        )
    fg = bytes(int(c) & 0xFF for c in fg_rgb)
    bg = bytes(int(c) & 0xFF for c in bg_rgb)
    if len(fg) != 3 or len(bg) != 3:
        raise ValueError("fg_rgb and bg_rgb must be 3-tuples of 0..255")

    mirrored_glyphs: list[bytes] = []
    for ch in normalized:
        raw = glyph_fn(ch)
        if len(raw) != 10:
            raise ValueError(f"glyph_fn({ch!r}) must return exactly 10 bytes, got {len(raw)}")
        mirrored_glyphs.append(bytes(reverse_bits_byte(b) for b in raw))

    body = bytearray()
    body.extend(
        (
            len(normalized) & 0xFF,
            0x00,
            0x01,
            0x01,
            effect_code & 0xFF,
            0x50,
            0x00,
        )
    )
    body.extend(fg)
    body.extend(bg)
    body.extend(b"\x00\x00")
    body.extend(fg)
    body.extend(bg)

    body.extend(mirrored_glyphs[0])
    body.extend(b"\x00" * (4 if len(mirrored_glyphs) > 1 else 3))

    for idx, glyph in enumerate(mirrored_glyphs[1:], start=1):
        body.extend(fg)
        body.extend(bg)
        body.extend(glyph)
        body.extend(b"\x00" * (4 if idx < len(mirrored_glyphs) - 1 else 3))

    expected_len = 20 * len(normalized) + 14
    if len(body) != expected_len:
        raise AssertionError(
            f"Native text record body length mismatch: {len(body)} != {expected_len}"
        )
    return bytes(body)


def build_native_text_payload(
    text: str,
    fg_rgb: tuple[int, int, int],
    bg_rgb: tuple[int, int, int],
    effect_code: int,
    glyph_fn: Callable[[str], bytes],
    route_marker: int = NATIVE_TYPE4_ROUTE_MARKER,
) -> bytes:
    """Wrap native text record body into the verified type-4 packet envelope."""
    total_data = build_native_text_record_body(
        text=text,
        fg_rgb=fg_rgb,
        bg_rgb=bg_rgb,
        effect_code=effect_code,
        glyph_fn=glyph_fn,
    )
    packet = bytearray()
    packet.extend((len(total_data) + 15).to_bytes(2, "little"))
    packet.extend(b"\x00\x01")
    packet.append(0x00)
    packet.extend(len(total_data).to_bytes(4, "little"))
    packet.extend((zlib.crc32(total_data) & 0xFFFFFFFF).to_bytes(4, "little"))
    packet.extend((0x00, route_marker & 0xFF))
    packet.extend(total_data)
    return bytes(packet)
