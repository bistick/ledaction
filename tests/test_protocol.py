"""Byte-exact unit tests for B.K. Light ACT1033/ACT1025/ACT1026 BLE protocol."""

from __future__ import annotations

import zlib

import pytest

from custom_components.ledaction.fonts import render_glyph_8x10
from custom_components.ledaction.protocol import (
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
    chunk_bytes,
    is_final_ack,
    is_frame_ack,
    is_hello_ack,
    is_version_ack,
    is_window_ack,
    resolve_effect_code,
    reverse_bits_byte,
    safe_chunk_size_for_mtu,
)


def test_handshake_hello_and_acks() -> None:
    hello = build_handshake_hello(14, 6, 50)
    assert hello == bytes.fromhex("08 00 01 80 0E 06 32 00")

    # Standard ACT1026 ACK
    assert is_hello_ack(bytes.fromhex("0C 00 01 80 81 06 32 00 00 01 00 01"))
    # Issue #14 variant ACT1026 ACK (byte 8 changed 00 -> 08)
    assert is_hello_ack(bytes.fromhex("0C 00 01 80 81 06 32 00 08 01 00 01"))
    # ACT1025 64x16 11-byte variant ACK
    assert is_hello_ack(bytes.fromhex("0B 00 01 80 83 06 32 00 00 01 00"))
    # Negative cases
    assert not is_hello_ack(bytes.fromhex("05 00 02 00 03"))
    assert not is_hello_ack(b"\x01\x02")

    assert HANDSHAKE_VERSION == bytes.fromhex("04 00 05 80")
    assert is_version_ack(bytes.fromhex("08 00 05 80 0B 03 07 02"))
    assert is_version_ack(bytes.fromhex("08 00 05 80 0E 03 07 01"))
    assert not is_version_ack(bytes.fromhex("08 00 01 80 00 00 00 00"))

    assert is_frame_ack(bytes.fromhex("05 00 02 00 03"))
    assert not is_frame_ack(bytes.fromhex("05 00 04 80 32"))
    assert FRAME_VALIDATION == bytes.fromhex("05 00 00 01 00")


def test_power_brightness_orientation_commands() -> None:
    assert build_power_command(True) == bytes.fromhex("05 00 07 01 01")
    assert build_power_command(False) == bytes.fromhex("05 00 07 01 00")

    assert build_brightness_command(1) == bytes.fromhex("05 00 04 80 01")
    assert build_brightness_command(60) == bytes.fromhex("05 00 04 80 3C")
    assert build_brightness_command(100) == bytes.fromhex("05 00 04 80 64")
    with pytest.raises(ValueError):
        build_brightness_command(0)
    with pytest.raises(ValueError):
        build_brightness_command(101)
    with pytest.raises(ValueError):
        build_brightness_command(True)  # type: ignore[arg-type]

    assert build_orientation_command(0) == bytes.fromhex("05 00 06 80 00")
    assert build_orientation_command(90) == bytes.fromhex("05 00 06 80 01")
    assert build_orientation_command(180) == bytes.fromhex("05 00 06 80 02")
    assert build_orientation_command(270) == bytes.fromhex("05 00 06 80 03")
    with pytest.raises(ValueError):
        build_orientation_command(45)


def test_build_png_frame_envelope() -> None:
    fake_png = b"\x89PNG\r\n\x1a\n" + b"\x00\x11\x22\x33" * 5
    frame = build_png_frame(fake_png)
    assert len(frame) == len(fake_png) + 15
    assert int.from_bytes(frame[0:2], "little") == len(fake_png) + 15
    assert frame[2:5] == b"\x02\x00\x00"
    assert int.from_bytes(frame[5:9], "little") == len(fake_png)
    assert int.from_bytes(frame[9:13], "little") == (zlib.crc32(fake_png) & 0xFFFFFFFF)
    assert frame[13:15] == b"\x00\x65"
    assert frame[15:] == fake_png

    with pytest.raises(ValueError):
        build_png_frame(b"")


def test_chunking_and_mtu_calculation() -> None:
    assert safe_chunk_size_for_mtu(None) == 240
    assert safe_chunk_size_for_mtu(247) == 244
    assert safe_chunk_size_for_mtu(517) == 509
    assert safe_chunk_size_for_mtu(23) == 20

    chunks = chunk_bytes(bytes(range(250)), 100)
    assert [len(c) for c in chunks] == [100, 100, 50]
    assert b"".join(chunks) == bytes(range(250))


def test_native_text_type4_payload() -> None:
    assert reverse_bits_byte(0b10000001) == 0b10000001
    assert reverse_bits_byte(0b11000000) == 0b00000011
    assert reverse_bits_byte(0b10110010) == 0b01001101

    preamble = build_native_text_preamble(channel=3)
    assert preamble == [
        bytes.fromhex("05 00 12 80 07"),
        bytes.fromhex("07 00 08 80 01 00 03"),
    ]

    assert resolve_effect_code("scroll-left") == 1
    assert resolve_effect_code("scroll_right") == 2
    assert resolve_effect_code("fixed") == 0
    assert resolve_effect_code("laser") == 8
    with pytest.raises(ValueError):
        resolve_effect_code("unknown")

    for text in ("A", "OK", "CIAO MONDO!"):
        pkt = build_native_text_payload(
            text=text,
            fg_rgb=(0xFF, 0xD7, 0x00),
            bg_rgb=(0x00, 0x00, 0x00),
            effect_code=1,
            glyph_fn=render_glyph_8x10,
        )
        body = pkt[15:]
        expected_body_len = 20 * len(text) + 14
        assert len(body) == expected_body_len
        assert int.from_bytes(pkt[0:2], "little") == expected_body_len + 15
        assert pkt[2:5] == b"\x00\x01\x00"
        assert int.from_bytes(pkt[5:9], "little") == expected_body_len
        assert int.from_bytes(pkt[9:13], "little") == (zlib.crc32(body) & 0xFFFFFFFF)
        assert pkt[13:15] == b"\x00\x65"
        assert body[0] == len(text)
        assert body[4] == 1


def test_build_gif_windows_and_acks() -> None:
    # Single-window GIF (< 12 KiB)
    small_gif = b"GIF89a" + b"\x42" * 500
    wins = build_gif_windows(small_gif, save_slot=0)
    assert len(wins) == 1
    w0 = wins[0]
    assert int.from_bytes(w0[0:2], "little") == len(w0)
    assert w0[2:5] == bytes([0x03, 0x00, 0x00])
    assert int.from_bytes(w0[5:9], "little") == len(small_gif)
    assert int.from_bytes(w0[9:13], "little") == (zlib.crc32(small_gif) & 0xFFFFFFFF)
    assert w0[13:15] == bytes([0x02, 0x00])
    assert w0[15:] == small_gif

    # Multi-window GIF (> 12 KiB)
    big_gif = b"GIF89a" + b"\xAB" * 15000
    mw = build_gif_windows(big_gif, save_slot=2)
    assert len(mw) == 2
    assert mw[0][4] == 0x00  # first window option
    assert mw[1][4] == 0x02  # continuation window option
    assert mw[0][14] == 0x02  # save_slot
    assert mw[0][15:] + mw[1][15:] == big_gif

    with pytest.raises(ValueError):
        build_gif_windows(b"")

    assert is_window_ack(bytes.fromhex("05 00 03 00 00"))
    assert is_window_ack(bytes.fromhex("05 00 03 00 01"))
    assert is_window_ack(bytes.fromhex("05 00 03 00 03"))
    assert not is_window_ack(bytes.fromhex("05 00 03 00 02"))
    assert is_final_ack(bytes.fromhex("05 00 03 00 03"))
    assert not is_final_ack(bytes.fromhex("05 00 03 00 01"))
