"""Unit tests for bitmap fonts, icons, colors, and 64x16 / 32x32 page rendering."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO

from PIL import Image

from custom_components.ledaction.fonts import render_glyph_8x10
from custom_components.ledaction.icons import ICONS, weather_icon_for_state
from custom_components.ledaction.renderer import (
    evaluate_thresholds,
    image_digest,
    image_to_png_bytes,
    parse_color,
    render_led_preview_png,
    render_page,
    temperature_color,
)


def _has_lit_pixels(img: Image.Image) -> bool:
    data = img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata()
    return any(r > 0 or g > 0 or b > 0 for r, g, b in data)


def test_color_and_thresholds() -> None:
    assert parse_color("#ff00aa") == (255, 0, 170)
    assert parse_color("#0f8") == (0, 255, 136)
    assert parse_color("cyan") == (0, 225, 255)
    assert parse_color([10, 300, -5]) == (10, 255, 0)
    assert parse_color("invalid", (1, 2, 3)) == (1, 2, 3)

    assert temperature_color(2.0) == (90, 185, 255)
    assert temperature_color(20.0) == (65, 235, 110)
    assert temperature_color(30.0) == (255, 75, 55)

    rules = [
        {"below": 20, "color": "red"},
        {"below": 50, "color": "orange"},
        {"above": 80, "color": "green"},
    ]
    assert evaluate_thresholds(15, rules, (255, 255, 255)) == (255, 55, 55)
    assert evaluate_thresholds(40, rules, (255, 255, 255)) == (255, 140, 0)
    assert evaluate_thresholds(95, rules, (255, 255, 255)) == (45, 230, 95)
    assert evaluate_thresholds(65, rules, (1, 2, 3)) == (1, 2, 3)


def test_all_icons_and_weather_mapping() -> None:
    assert weather_icon_for_state("sunny") == "sun"
    assert weather_icon_for_state("clear-night") == "moon"
    assert weather_icon_for_state("rainy") == "rain"
    assert weather_icon_for_state("lightning-rainy") == "storm"
    assert weather_icon_for_state("unknown") == "partly_cloudy"

    for icon_name in ICONS:
        img = render_page("sensor", {"icon": icon_name, "label": "TEST", "value": "42"}, 64, 16)
        assert img.size == (64, 16)
        assert _has_lit_pixels(img)


def test_all_page_types_64x16_and_32x32() -> None:
    now = datetime(2026, 12, 30, 17, 42, 15)
    cases = [
        ("clock", {"now": now, "show_date": True, "show_day_bar": True}),
        ("clock", {"now": now, "show_date": False, "show_seconds": True}),
        ("clock_temp", {"now": now, "value": "21.4°", "raw_value": 21.4}),
        ("weather", {"condition": "rainy", "value": "13°", "raw_value": 13, "subtitle": "UR 80%"}),
        ("sensor", {"icon": "solar", "label": "SOLARE", "value": "3.2kW", "raw_value": 3.2}),
        ("dual_sensor", {"label": "PV", "value": "3.2kW", "label2": "USO", "value2": "0.9kW"}),
        ("progress", {"icon": "battery", "label": "BATT", "value": "78%", "raw_value": 78}),
        ("text", {"text": "Ciao Casa!"}),
        ("alert", {"icon": "washing", "text": "LAVATRICE FINITA!", "color": "#FFD700"}),
    ]

    for w, h in ((64, 16), (32, 32)):
        for ptype, data in cases:
            img = render_page(ptype, data, width=w, height=h)
            assert img.size == (w, h)
            assert img.mode == "RGB"
            assert _has_lit_pixels(img), f"Blank render for {ptype} at {w}x{h}"
            png_bytes = image_to_png_bytes(img)
            assert png_bytes.startswith(b"\x89PNG")

            # Verify rotation 180 returns valid flipped image
            img_rot = render_page(ptype, data, width=w, height=h, rotation=180)
            assert img_rot.size == (w, h)
            assert image_digest(img_rot) != image_digest(img)


def test_led_preview_png_dimensions() -> None:
    img = render_page("clock", {"now": datetime(2026, 12, 30, 12, 0)}, 64, 16)
    preview_bytes = render_led_preview_png(img, scale=10, padding=8)
    decoded = Image.open(BytesIO(preview_bytes))
    assert decoded.size == (64 * 10 + 16, 16 * 10 + 16)


def test_render_glyph_8x10() -> None:
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!?:°":
        raw = render_glyph_8x10(ch)
        assert len(raw) == 10
        assert any(b != 0 for b in raw)
