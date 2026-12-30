"""Info-panel page renderer for 64x16 (ACT1033/ACT1025) and 32x32 (ACT1026) LEDs.

Pure Pillow implementation with crisp pixel bitmap fonts, custom pixel-art
icons, smart layouts, and a dark-bezel LED dot-matrix preview generator for
Home Assistant's ``image`` entity.
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from io import BytesIO
from typing import Any

from PIL import Image, ImageDraw

from .fonts import draw_text, measure_text
from .icons import draw_icon, icon_size, weather_icon_for_state

RGB = tuple[int, int, int]

ITALIAN_MONTHS = (
    "GEN", "FEB", "MAR", "APR", "MAG", "GIU",
    "LUG", "AGO", "SET", "OTT", "NOV", "DIC",
)
ITALIAN_DAYS = ("LUN", "MAR", "MER", "GIO", "VEN", "SAB", "DOM")

NAMED_COLORS: dict[str, RGB] = {
    "white": (255, 255, 255),
    "black": (0, 0, 0),
    "red": (255, 55, 55),
    "green": (45, 230, 95),
    "blue": (65, 145, 255),
    "cyan": (0, 225, 255),
    "yellow": (255, 215, 0),
    "orange": (255, 140, 0),
    "amber": (255, 185, 0),
    "purple": (195, 95, 255),
    "magenta": (255, 65, 200),
    "pink": (255, 110, 175),
    "grey": (130, 140, 155),
    "gray": (130, 140, 155),
}


def parse_color(value: Any, default: RGB = (255, 255, 255)) -> RGB:
    """Parse hex strings (#RRGGBB / #RGB), named colors, or RGB tuples/lists."""
    if value is None:
        return default
    if isinstance(value, (tuple, list)) and len(value) == 3:
        return (
            max(0, min(255, int(value[0]))),
            max(0, min(255, int(value[1]))),
            max(0, min(255, int(value[2]))),
        )
    text = str(value).strip().lower()
    if not text:
        return default
    if text in NAMED_COLORS:
        return NAMED_COLORS[text]
    hex_str = text.lstrip("#")
    if len(hex_str) == 3:
        hex_str = "".join(c * 2 for c in hex_str)
    if len(hex_str) == 6:
        try:
            return (
                int(hex_str[0:2], 16),
                int(hex_str[2:4], 16),
                int(hex_str[4:6], 16),
            )
        except ValueError:
            return default
    return default


def temperature_color(temp: float | None, fallback: RGB = (255, 200, 60)) -> RGB:
    """Return an intuitive color for a Celsius temperature reading."""
    if temp is None:
        return fallback
    if temp <= 5.0:
        return (90, 185, 255)   # cold blue
    if temp <= 14.0:
        return (0, 225, 225)    # cool cyan
    if temp <= 21.5:
        return (65, 235, 110)   # comfortable green
    if temp <= 26.5:
        return (255, 205, 45)   # warm amber
    return (255, 75, 55)        # hot red


def evaluate_thresholds(
    raw_value: Any,
    thresholds: list[dict[str, Any]] | None,
    default_color: RGB,
) -> RGB:
    """Select color based on ordered numeric threshold rules.

    Each rule may contain ``below`` or ``above`` and ``color``.
    """
    if not thresholds:
        return default_color
    try:
        num = float(str(raw_value).replace(",", "."))
    except (TypeError, ValueError):
        return default_color

    for rule in thresholds:
        color = parse_color(rule.get("color"), default_color)
        if "below" in rule and num < float(rule["below"]):
            return color
        if "above" in rule and num > float(rule["above"]):
            return color
    return default_color


def _draw_day_bar(
    pixels: Any,
    width: int,
    height: int,
    weekday: int,
    x_start: int,
    y: int,
    active_color: RGB = (0, 225, 255),
    idle_color: RGB = (55, 65, 80),
) -> None:
    """Draw a 7-segment weekday bar (Mon=0..Sun=6)."""
    seg_w = 5
    gap = 2
    for day_idx in range(7):
        sx = x_start + day_idx * (seg_w + gap)
        color = active_color if day_idx == weekday else idle_color
        for dx in range(seg_w):
            px = sx + dx
            if 0 <= px < width and 0 <= y < height:
                pixels[px, y] = color


def _render_clock(img: Image.Image, data: dict[str, Any]) -> None:
    pixels = img.load()
    w, h = img.size
    now: datetime = data.get("now") or datetime.now()
    color = parse_color(data.get("color"), (255, 255, 255))
    accent = parse_color(data.get("accent_color"), (0, 215, 255))
    show_seconds = bool(data.get("show_seconds", False))
    blink = bool(data.get("blink_colon", False))
    sep = " " if (blink and now.second % 2 == 1) else ":"
    time_str = f"{now:%H}{sep}{now:%M}"

    if h >= 32:
        # 32x32 square layout: big HH over MM with date below
        hh_str = f"{now:%H}"
        mm_str = f"{now:%M}"
        draw_text(pixels, w, h, hh_str, 0, 2, color, "6x10", spacing=1, align="center", box_width=w)
        draw_text(pixels, w, h, mm_str, 0, 14, accent, "6x10", spacing=1, align="center", box_width=w)
        date_str = f"{now.day} {ITALIAN_MONTHS[now.month - 1]}"
        draw_text(pixels, w, h, date_str, 0, 26, (170, 185, 205), "3x5", spacing=1, align="center", box_width=w)
        return

    # 64x16 wide layout
    show_date = bool(data.get("show_date", True))
    if show_date:
        # Left big HH:MM, right stacked day+date
        draw_text(pixels, w, h, time_str, 2, 2, color, "6x10", spacing=1)
        day_str = ITALIAN_DAYS[now.weekday()]
        date_str = f"{now.day:02d}/{now.month:02d}"
        draw_text(pixels, w, h, day_str, 39, 2, accent, "3x5", spacing=1, align="center", box_width=24)
        draw_text(pixels, w, h, date_str, 39, 8, (185, 195, 210), "3x5", spacing=1, align="center", box_width=24)
    elif show_seconds:
        full_time = f"{now:%H}{sep}{now:%M}"
        draw_text(pixels, w, h, full_time, 6, 2, color, "6x10", spacing=1)
        draw_text(pixels, w, h, f"{now:%S}", 45, 5, accent, "5x7", spacing=1)
    else:
        draw_text(pixels, w, h, time_str, 0, 2, color, "6x10", spacing=1, align="center", box_width=w)

    if data.get("show_day_bar", True):
        bar_w = 7 * 5 + 6 * 2  # 47 px
        _draw_day_bar(pixels, w, h, now.weekday(), (w - bar_w) // 2, h - 1, accent)


def _render_clock_temp(img: Image.Image, data: dict[str, Any]) -> None:
    pixels = img.load()
    w, h = img.size
    now: datetime = data.get("now") or datetime.now()
    clock_color = parse_color(data.get("color"), (255, 255, 255))
    temp_val = data.get("value", "--")
    temp_num = _try_float(data.get("raw_value", temp_val))
    temp_color = parse_color(data.get("value_color"), temperature_color(temp_num))
    temp_str = _format_temp_short(temp_val)

    if h >= 32:
        draw_text(pixels, w, h, f"{now:%H}:{now:%M}", 0, 4, clock_color, "5x7", spacing=1, align="center", box_width=w)
        for x in range(4, w - 4):
            pixels[x, 14] = (45, 55, 70)
        draw_text(pixels, w, h, temp_str, 0, 19, temp_color, "5x7", spacing=1, align="center", box_width=w)
        return

    # 64x16 layout: HH:MM (5x7 bold left) | divider | TEMP (5x7 right) + bottom label/daybar
    time_str = f"{now:%H}:{now:%M}"
    draw_text(pixels, w, h, time_str, 2, 4, clock_color, "5x7", spacing=1)

    div_x = 32
    for py in range(2, 13):
        pixels[div_x, py] = (50, 62, 82)

    draw_text(pixels, w, h, temp_str, div_x + 2, 4, temp_color, "5x7", spacing=1, align="center", box_width=w - div_x - 2)

    # Bottom weekday bar
    bar_w = 7 * 5 + 6 * 2
    _draw_day_bar(pixels, w, h, now.weekday(), (w - bar_w) // 2, h - 1, (0, 215, 255))


def _render_weather(img: Image.Image, data: dict[str, Any]) -> None:
    pixels = img.load()
    w, h = img.size
    icon = data.get("icon") or weather_icon_for_state(data.get("condition"))
    temp_val = data.get("value", "--")
    temp_num = _try_float(data.get("raw_value", temp_val))
    temp_color = parse_color(data.get("color"), temperature_color(temp_num))
    subtitle = str(data.get("subtitle") or data.get("label") or "").upper()
    temp_str = _format_temp_short(temp_val)

    iw, ih = icon_size(icon)
    if h >= 32:
        draw_icon(pixels, w, h, icon, (w - iw) // 2, 2)
        draw_text(pixels, w, h, temp_str, 0, 16, temp_color, "5x7", spacing=1, align="center", box_width=w)
        if subtitle:
            draw_text(pixels, w, h, subtitle[:8], 0, 25, (170, 190, 210), "3x5", spacing=1, align="center", box_width=w)
        return

    # 64x16 layout: 12x12 weather icon on left, big temp + compact subtitle on right
    draw_icon(pixels, w, h, icon, 2, (h - ih) // 2)
    text_x = 16
    box_w = w - text_x - 1
    if subtitle:
        draw_text(pixels, w, h, temp_str, text_x, 1, temp_color, "5x7", spacing=1, align="center", box_width=box_w)
        draw_text(pixels, w, h, subtitle, text_x, 10, (165, 195, 225), "3x5", spacing=1, align="center", box_width=box_w)
    else:
        draw_text(pixels, w, h, temp_str, text_x, 3, temp_color, "6x10", spacing=1, align="center", box_width=box_w)


def _render_sensor(img: Image.Image, data: dict[str, Any]) -> None:
    pixels = img.load()
    w, h = img.size
    icon = data.get("icon") or "home"
    label = str(data.get("label") or "").upper()
    value = str(data.get("value", "--"))
    base_color = parse_color(data.get("color"), (0, 225, 255))
    val_color = evaluate_thresholds(data.get("raw_value", value), data.get("thresholds"), base_color)
    label_color = parse_color(data.get("label_color"), (180, 190, 205))
    icon_tint = parse_color(data.get("icon_color")) if data.get("icon_color") else None

    iw, ih = icon_size(icon)
    if h >= 32:
        draw_icon(pixels, w, h, icon, (w - iw) // 2, 2, tint=icon_tint)
        if label:
            draw_text(pixels, w, h, label[:8], 0, 15, label_color, "3x5", spacing=1, align="center", box_width=w)
        font_name = "5x7" if measure_text(value, "5x7") <= w else "3x5"
        draw_text(pixels, w, h, value, 0, 23, val_color, font_name, spacing=1, align="center", box_width=w)
        return

    # 64x16 layout: icon left, label top (3x5), value bottom (5x7 or 3x5 if wide)
    x_offset = 2
    if iw:
        draw_icon(pixels, w, h, icon, 2, (h - ih) // 2, tint=icon_tint)
        x_offset = 2 + iw + 3

    box_w = w - x_offset - 1
    if label:
        draw_text(pixels, w, h, label, x_offset, 1, label_color, "3x5", spacing=1, align="center", box_width=box_w)
        font_name = "5x7" if measure_text(value, "5x7") <= box_w else "3x5"
        y_val = 8 if font_name == "5x7" else 9
        draw_text(pixels, w, h, value, x_offset, y_val, val_color, font_name, spacing=1, align="center", box_width=box_w)
    else:
        font_name = "6x10" if measure_text(value, "6x10") <= box_w else ("5x7" if measure_text(value, "5x7") <= box_w else "3x5")
        fh = 10 if font_name == "6x10" else (7 if font_name == "5x7" else 5)
        draw_text(pixels, w, h, value, x_offset, (h - fh) // 2, val_color, font_name, spacing=1, align="center", box_width=box_w)


def _render_dual_sensor(img: Image.Image, data: dict[str, Any]) -> None:
    pixels = img.load()
    w, h = img.size
    rows = [
        (
            str(data.get("label", "IN")).upper(),
            str(data.get("value", "--")),
            parse_color(data.get("color"), (65, 225, 115)),
            data.get("raw_value", data.get("value")),
            data.get("thresholds"),
        ),
        (
            str(data.get("label2", "OUT")).upper(),
            str(data.get("value2", "--")),
            parse_color(data.get("color2"), (255, 185, 45)),
            data.get("raw_value2", data.get("value2")),
            data.get("thresholds2"),
        ),
    ]

    if h >= 32:
        for idx, (label, value, color, raw, th) in enumerate(rows):
            y_base = 2 + idx * 16
            c = evaluate_thresholds(raw, th, color)
            draw_text(pixels, w, h, label[:7], 0, y_base, (175, 190, 210), "3x5", spacing=1, align="center", box_width=w)
            draw_text(pixels, w, h, value, 0, y_base + 6, c, "5x7", spacing=1, align="center", box_width=w)
        return

    # 64x16 layout: two crisp stacked rows at y=2 and y=9 with subtle divider at y=8
    for x in range(1, w - 1):
        pixels[x, 8] = (28, 34, 46)

    for idx, (label, value, color, raw, th) in enumerate(rows):
        ry = 1 if idx == 0 else 10
        c = evaluate_thresholds(raw, th, color)
        # 2x5 colored indicator bar on left
        for dy in range(5):
            pixels[1, ry + dy] = c
            pixels[2, ry + dy] = c
        draw_text(pixels, w, h, label, 5, ry, (185, 195, 210), "3x5", spacing=1, align="left")
        draw_text(pixels, w, h, value, 0, ry, c, "3x5", spacing=1, align="right", box_width=w - 1)


def _render_progress(img: Image.Image, data: dict[str, Any]) -> None:
    pixels = img.load()
    w, h = img.size
    icon = data.get("icon") or "battery"
    label = str(data.get("label") or "BATT").upper()
    raw_pct = _try_float(data.get("raw_value", data.get("value")))
    min_v = float(data.get("min", 0.0))
    max_v = float(data.get("max", 100.0))
    pct = 0.0 if raw_pct is None else max(0.0, min(1.0, (raw_pct - min_v) / max(1e-6, max_v - min_v)))

    if raw_pct is None:
        default_bar_color: RGB = (120, 130, 145)
    elif pct <= 0.2:
        default_bar_color = (255, 60, 55)
    elif pct <= 0.5:
        default_bar_color = (255, 185, 0)
    else:
        default_bar_color = (45, 230, 95)

    bar_color = parse_color(data.get("color"), default_bar_color)
    bar_color = evaluate_thresholds(raw_pct, data.get("thresholds"), bar_color)
    value_str = str(data.get("value", f"{int(round(pct * 100))}%"))

    iw, ih = icon_size(icon)
    if h >= 32:
        draw_icon(pixels, w, h, icon, (w - iw) // 2, 2)
        draw_text(pixels, w, h, value_str, 0, 14, bar_color, "5x7", spacing=1, align="center", box_width=w)
        _draw_bar(pixels, 3, 24, w - 6, 5, pct, bar_color)
        return

    # 64x16 layout: left icon, top label + value, bottom bordered progress bar
    x_offset = 2
    if iw:
        draw_icon(pixels, w, h, icon, 2, (h - ih) // 2)
        x_offset = 2 + iw + 3

    bar_w = w - x_offset - 2
    draw_text(pixels, w, h, label, x_offset, 2, (190, 200, 215), "3x5", spacing=1, align="left")
    draw_text(pixels, w, h, value_str, x_offset, 2, bar_color, "3x5", spacing=1, align="right", box_width=bar_w)
    _draw_bar(pixels, x_offset, 9, bar_w, 5, pct, bar_color)


def _draw_bar(pixels: Any, x: int, y: int, width: int, height: int, pct: float, color: RGB) -> None:
    border = (90, 105, 125)
    for dx in range(width):
        pixels[x + dx, y] = border
        pixels[x + dx, y + height - 1] = border
    for dy in range(height):
        pixels[x, y + dy] = border
        pixels[x + width - 1, y + dy] = border

    inner_w = max(0, width - 2)
    fill_w = int(round(inner_w * max(0.0, min(1.0, pct))))
    for dx in range(inner_w):
        c = color if dx < fill_w else (18, 22, 30)
        for dy in range(1, height - 1):
            pixels[x + 1 + dx, y + dy] = c


def _render_text_or_alert(img: Image.Image, data: dict[str, Any], is_alert: bool) -> None:
    pixels = img.load()
    w, h = img.size
    text = str(data.get("text") or data.get("value") or "").strip()
    color = parse_color(data.get("color"), (255, 215, 0) if is_alert else (255, 255, 255))
    icon = data.get("icon") or ("bell" if is_alert else None)
    border_color = parse_color(data.get("accent_color"), (255, 75, 55))

    if is_alert and h >= 16:
        for px in range(w):
            pixels[px, 0] = border_color
            pixels[px, h - 1] = border_color

    x_offset = 2
    if icon:
        iw, ih = icon_size(icon)
        if iw and h >= 16:
            draw_icon(pixels, w, h, icon, 2, (h - ih) // 2)
            x_offset = 2 + iw + 2

    box_w = max(1, w - x_offset - 1)
    if measure_text(text, "5x7", spacing=1) <= box_w:
        draw_text(pixels, w, h, text, x_offset, (h - 7) // 2, color, "5x7", spacing=1, align="center", box_width=box_w)
    elif measure_text(text.upper(), "3x5", spacing=1) <= box_w:
        draw_text(pixels, w, h, text.upper(), x_offset, (h - 5) // 2, color, "3x5", spacing=1, align="center", box_width=box_w)
    else:
        # Word-wrap into 2 crisp 3x5 lines
        line1, line2 = _wrap_two_lines(text.upper(), box_w, "3x5")
        if line2:
            y1 = 2 if is_alert else 2
            y2 = 9 if is_alert else 9
            draw_text(pixels, w, h, line1, x_offset, y1, color, "3x5", spacing=1, align="center", box_width=box_w)
            draw_text(pixels, w, h, line2, x_offset, y2, color, "3x5", spacing=1, align="center", box_width=box_w)
        else:
            draw_text(pixels, w, h, line1, x_offset, (h - 5) // 2, color, "3x5", spacing=1, align="center", box_width=box_w)


def _wrap_two_lines(text: str, max_w: int, font_name: str) -> tuple[str, str]:
    words = text.split()
    if not words:
        return ("", "")
    line1 = ""
    rest: list[str] = []
    for idx, word in enumerate(words):
        candidate = f"{line1} {word}".strip()
        if measure_text(candidate, font_name, spacing=1) <= max_w:
            line1 = candidate
        else:
            rest = words[idx:]
            break
    if not line1:
        # Single long word: hard split
        split_at = len(text) // 2
        return (_truncate(text[:split_at], max_w, font_name), _truncate(text[split_at:], max_w, font_name))
    line2 = _truncate(" ".join(rest), max_w, font_name) if rest else ""
    return (line1, line2)


def _truncate(text: str, max_w: int, font_name: str) -> str:
    if measure_text(text, font_name, spacing=1) <= max_w:
        return text
    out = text
    while out and measure_text(out, font_name, spacing=1) > max_w:
        out = out[:-1]
    return out


def _try_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        return float(str(val).replace("°C", "").replace("°", "").replace("%", "").replace(",", ".").strip())
    except (TypeError, ValueError):
        return None


def _format_temp_short(val: Any) -> str:
    num = _try_float(val)
    if num is None:
        text = str(val)
        return text if text.endswith("°") or text == "--" else f"{text}°"
    if abs(num - round(num)) < 0.05 or abs(num) >= 100:
        return f"{int(round(num))}°"
    return f"{num:.1f}°"


def render_page(
    page_type: str,
    data: dict[str, Any] | None = None,
    width: int = 64,
    height: int = 16,
    rotation: int = 0,
) -> Image.Image:
    """Render a single informational page as an exact-resolution RGB PIL Image."""
    payload = dict(data or {})
    bg = parse_color(payload.get("background"), (0, 0, 0))
    img = Image.new("RGB", (width, height), bg)

    ptype = (page_type or "clock").strip().lower()
    if ptype == "clock":
        _render_clock(img, payload)
    elif ptype == "clock_temp":
        _render_clock_temp(img, payload)
    elif ptype == "weather":
        _render_weather(img, payload)
    elif ptype == "sensor":
        _render_sensor(img, payload)
    elif ptype == "dual_sensor":
        _render_dual_sensor(img, payload)
    elif ptype == "progress":
        _render_progress(img, payload)
    elif ptype == "alert":
        _render_text_or_alert(img, payload, is_alert=True)
    else:
        _render_text_or_alert(img, payload, is_alert=False)

    if rotation % 360:
        img = img.rotate(rotation % 360, expand=False)
    return img


def image_to_png_bytes(img: Image.Image) -> bytes:
    """Encode an RGB PIL Image into PNG bytes ready for BLE upload."""
    buf = BytesIO()
    img.convert("RGB").save(buf, format="PNG", optimize=False)
    return buf.getvalue()


def image_digest(img: Image.Image) -> str:
    """Compute a deterministic hash of raw RGB pixels for frame deduplication."""
    return hashlib.sha256(img.convert("RGB").tobytes()).hexdigest()


def render_led_preview_png(
    img: Image.Image,
    scale: int = 10,
    padding: int = 8,
    bezel_color: RGB = (16, 18, 24),
    off_led_color: RGB = (26, 29, 36),
) -> bytes:
    """Generate a dark-bezel upscaled LED dot-matrix preview PNG."""
    preview = render_led_preview_image(
        img,
        scale=scale,
        padding=padding,
        bezel_color=bezel_color,
        off_led_color=off_led_color,
    )
    buf = BytesIO()
    preview.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def render_led_preview_image(
    img: Image.Image,
    scale: int = 10,
    padding: int = 8,
    bezel_color: RGB = (16, 18, 24),
    off_led_color: RGB = (26, 29, 36),
) -> Image.Image:
    """Return an upscaled dark-bezel LED matrix preview Image."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    src = rgb.load()
    out_w = w * scale + padding * 2
    out_h = h * scale + padding * 2
    canvas = Image.new("RGB", (out_w, out_h), bezel_color)
    draw = ImageDraw.Draw(canvas)

    # Outer LED panel frame
    draw.rectangle(
        [padding - 3, padding - 3, out_w - padding + 2, out_h - padding + 2],
        fill=(6, 7, 10),
        outline=(42, 48, 60),
        width=1,
    )

    gap = 1 if scale >= 5 else 0
    for y in range(h):
        for x in range(w):
            r, g, b = src[x, y]
            if r == 0 and g == 0 and b == 0:
                dot_color = off_led_color
            else:
                dot_color = (r, g, b)
            x0 = padding + x * scale + gap
            y0 = padding + y * scale + gap
            x1 = padding + (x + 1) * scale - 1 - (1 if scale >= 9 else 0)
            y1 = padding + (y + 1) * scale - 1 - (1 if scale >= 9 else 0)
            draw.rounded_rectangle([x0, y0, x1, y1], radius=max(1, scale // 5), fill=dot_color)
    return canvas
