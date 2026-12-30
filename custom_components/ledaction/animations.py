"""Procedural pixel-art GIF animation studio for 64x16 and 32x32 LED panels.

All animations are pure Python + Pillow (zero Home Assistant or Bleak imports),
deterministic, high-contrast, and quantized without dithering so LED dots stay
razor sharp and compact (typically 2-8 KB per animated GIF).
"""

from __future__ import annotations

import math
from io import BytesIO

from PIL import Image, ImageDraw

from .const import ANIMATION_NAMES
from .fonts import draw_text, measure_text
from .icons import draw_icon, icon_size
from .renderer import render_led_preview_image

RGB = tuple[int, int, int]


def _clamp(val: float, lo: float = 0.0, hi: float = 255.0) -> int:
    return int(max(lo, min(hi, round(val))))


def _blend(base: RGB, overlay: RGB, alpha: float) -> RGB:
    a = max(0.0, min(1.0, alpha))
    return (
        _clamp(base[0] * (1.0 - a) + overlay[0] * a),
        _clamp(base[1] * (1.0 - a) + overlay[1] * a),
        _clamp(base[2] * (1.0 - a) + overlay[2] * a),
    )


def _hsv_to_rgb(h: float, s: float = 1.0, v: float = 1.0) -> RGB:
    h = h % 1.0
    i = int(h * 6.0)
    f = h * 6.0 - i
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    idx = i % 6
    if idx == 0:
        r, g, b = v, t, p
    elif idx == 1:
        r, g, b = q, v, p
    elif idx == 2:
        r, g, b = p, v, t
    elif idx == 3:
        r, g, b = p, q, v
    elif idx == 4:
        r, g, b = t, p, v
    else:
        r, g, b = v, p, q
    return (_clamp(r * 255), _clamp(g * 255), _clamp(b * 255))


def _draw_outlined_text(
    pixels: object,
    w: int,
    h: int,
    text: str,
    x: int,
    y: int,
    color: RGB,
    font_name: str = "3x5",
    align: str = "center",
    box_width: int | None = None,
    outline: RGB = (0, 0, 0),
) -> None:
    """Draw readable pixel text with a subtle 4-way dark outline."""
    for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        draw_text(pixels, w, h, text, x + ox, y + oy, outline, font_name, spacing=1, align=align, box_width=box_width)
    draw_text(pixels, w, h, text, x, y, color, font_name, spacing=1, align=align, box_width=box_width)


def _anim_doorbell(text: str | None, w: int, h: int) -> tuple[list[Image.Image], int]:
    label = (text or "CITOFONO!").strip().upper()
    frames: list[Image.Image] = []
    n_frames = 16
    for i in range(n_frames):
        phase = i / n_frames
        img = Image.new("RGB", (w, h), (4, 6, 12))
        px = img.load()

        # Pulsing amber/red top & bottom border
        pulse = 0.45 + 0.55 * abs(math.sin(phase * 4.0 * math.pi))
        border_c = (_clamp(255 * pulse), _clamp(110 * pulse), _clamp(20 * pulse))
        for x in range(w):
            px[x, 0] = border_c
            px[x, h - 1] = border_c
            # Traveling bright spark along borders
            if (x - i * 4) % 16 < 3:
                px[x, 0] = (255, 240, 120)
                px[x, h - 1] = (255, 240, 120)

        # Oscillating golden bell
        swing = int(round(math.sin(phase * 6.0 * math.pi) * 1.4))
        iw, ih = icon_size("bell")
        bx = 3 + swing if h < 32 else (w - iw) // 2 + swing
        by = (h - ih) // 2 if h < 32 else 3
        draw_icon(px, w, h, "bell", bx, by)

        # Expanding sound wave arcs (kept strictly to the right of the bell)
        if h < 32:
            cx, cy = 8 + swing, h // 2
            wave_min_x = bx + iw
            for wave_idx in range(2):
                radius = 5.0 + ((phase * 10.0 + wave_idx * 5.0) % 10.0)
                fade = max(0.0, 1.0 - (radius - 5.0) / 10.0)
                wc = (_clamp(50 * fade), _clamp(235 * fade), _clamp(255 * fade))
                for y in range(2, h - 2):
                    dy = y - cy
                    for x in range(wave_min_x, min(w - 1, 24)):
                        dx = x - cx
                        if dx > 0 and abs(math.hypot(dx, dy) - radius) < 0.7:
                            px[x, y] = _blend(px[x, y], wc, 0.9)

            # Label text pulsing warm yellow -> white
            text_c = (255, 255, 255) if (i // 2) % 2 == 0 else (255, 215, 45)
            box_x = 16
            box_w = w - box_x - 2
            font_name = "5x7" if measure_text(label, "5x7") <= box_w else "3x5"
            fh = 7 if font_name == "5x7" else 5
            _draw_outlined_text(px, w, h, label, box_x, (h - fh) // 2, text_c, font_name, align="center", box_width=box_w)
        else:
            text_c = (255, 255, 255) if (i // 2) % 2 == 0 else (255, 215, 45)
            _draw_outlined_text(px, w, h, label[:8], 0, 18, text_c, "3x5", align="center", box_width=w)

        frames.append(img)
    return frames, 85


def _anim_on_air(text: str | None, w: int, h: int) -> tuple[list[Image.Image], int]:
    label = (text or "ON AIR").strip().upper()
    frames: list[Image.Image] = []
    n_frames = 16
    for i in range(n_frames):
        phase = i / n_frames
        img = Image.new("RGB", (w, h), (10, 0, 2))
        px = img.load()

        # Subtle breathing crimson frame
        glow = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(phase * 2.0 * math.pi))
        edge_c = (_clamp(220 * glow), _clamp(15 * glow), _clamp(25 * glow))
        for x in range(w):
            px[x, 0] = edge_c
            px[x, h - 1] = edge_c
        for y in range(h):
            px[0, y] = edge_c
            px[w - 1, y] = edge_c

        # Glowing REC dot
        rec_r = _clamp(180 + 75 * math.sin(phase * 4.0 * math.pi))
        dot_x, dot_y = (5, 7) if h < 32 else (5, 6)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                dist = math.hypot(dx, dy)
                if dist <= 1.6:
                    px[dot_x + dx, dot_y + dy] = (255, 30, 30) if dist < 1.1 else (rec_r, 0, 0)
                elif dist <= 2.4:
                    px[dot_x + dx, dot_y + dy] = (_clamp(90 * glow), 0, 0)

        # Label text
        if h < 32:
            tx = 10
            draw_text(px, w, h, label[:8], tx, 5, (255, 240, 240), "5x7" if len(label) <= 6 else "3x5", spacing=1)
            # 6 animated audio equalizer bars on the right
            eq_x = w - 16
            bar_count = 5
            for b in range(bar_count):
                amp = 0.25 + 0.75 * abs(math.sin(phase * 2.0 * math.pi + b * 1.15))
                bar_h = max(2, int(round(amp * 11)))
                bx = eq_x + b * 3
                for y_off in range(bar_h):
                    py = h - 3 - y_off
                    if y_off < 4:
                        bc = (45, 235, 95)
                    elif y_off < 8:
                        bc = (255, 200, 30)
                    else:
                        bc = (255, 55, 85)
                    if 0 <= bx < w and 1 <= py < h - 1:
                        px[bx, py] = bc
                        if bx + 1 < w - 1:
                            px[bx + 1, py] = bc
        else:
            _draw_outlined_text(px, w, h, label[:7], 0, 12, (255, 240, 240), "3x5", align="center", box_width=w)
            for b in range(7):
                amp = 0.25 + 0.75 * abs(math.sin(phase * 2.0 * math.pi + b * 0.9))
                bar_h = max(2, int(round(amp * 9)))
                bx = 4 + b * 3
                for y_off in range(bar_h):
                    py = h - 3 - y_off
                    bc = (45, 235, 95) if y_off < 4 else ((255, 200, 30) if y_off < 7 else (255, 55, 85))
                    px[bx, py] = bc
                    px[bx + 1, py] = bc

        frames.append(img)
    return frames, 90


def _anim_fireworks(text: str | None, w: int, h: int) -> tuple[list[Image.Image], int]:
    label = (text or "EVVIVA!").strip().upper()
    frames: list[Image.Image] = []
    n_frames = 20

    bursts = [
        (int(w * 0.20), int(h * 0.35), 0.00, 0.05),   # gold-orange
        (int(w * 0.80), int(h * 0.38), 0.22, 0.52),   # cyan-blue
        (int(w * 0.52), int(h * 0.28), 0.45, 0.86),   # magenta-pink
        (int(w * 0.32), int(h * 0.65), 0.68, 0.33),   # lime-green
        (int(w * 0.70), int(h * 0.68), 0.82, 0.14),   # warm amber
    ]
    spokes = 16
    angles = [2.0 * math.pi * k / spokes for k in range(spokes)]

    for i in range(n_frames):
        t = i / n_frames
        img = Image.new("RGB", (w, h), (3, 4, 10))
        px = img.load()

        # Subtle background twinkling stars
        for s in range(12):
            sx = (s * 17 + 5) % w
            sy = (s * 11 + 2) % h
            tw = 0.25 + 0.75 * abs(math.sin(t * 2.0 * math.pi + s * 1.7))
            px[sx, sy] = (_clamp(85 * tw), _clamp(90 * tw), _clamp(130 * tw))

        # Expanding radial multi-color bursts
        for cx, cy, start_t, base_hue in bursts:
            age = (t - start_t) % 1.0
            if age < 0.14:
                # Rising rocket spark trail
                ry = int(round((h - 1) - (h - 1 - cy) * (age / 0.14)))
                if 0 <= cx < w and 0 <= ry < h:
                    px[cx, ry] = (255, 255, 220)
                    if ry + 1 < h:
                        px[cx, ry + 1] = (255, 185, 50)
            elif age < 0.78:
                prog = (age - 0.14) / 0.64
                radius = 1.2 + prog * (11.5 if h < 32 else 13.0)
                brightness = max(0.0, 1.0 - (prog ** 1.8) * 0.88)
                # Bright flash core at burst onset
                if prog < 0.28:
                    core_c = _hsv_to_rgb(base_hue, 0.35, 1.0)
                    for oy in (-1, 0, 1):
                        for ox in (-1, 0, 1):
                            if 0 <= cx + ox < w and 0 <= cy + oy < h:
                                px[cx + ox, cy + oy] = core_c
                for k, ang in enumerate(angles):
                    col = _hsv_to_rgb(base_hue + (k % 3) * 0.08, 0.95, brightness)
                    sx = int(round(cx + math.cos(ang) * radius))
                    sy = int(round(cy + math.sin(ang) * radius * 0.75 + prog * prog * 2.0))
                    if 0 <= sx < w and 0 <= sy < h:
                        px[sx, sy] = (
                            max(px[sx, sy][0], col[0]),
                            max(px[sx, sy][1], col[1]),
                            max(px[sx, sy][2], col[2]),
                        )
                    # Inner vivid trail pixel
                    tx = int(round(cx + math.cos(ang) * (radius * 0.62)))
                    ty = int(round(cy + math.sin(ang) * (radius * 0.62) * 0.75))
                    if 0 <= tx < w and 0 <= ty < h:
                        tc = (_clamp(col[0] * 0.72), _clamp(col[1] * 0.72), _clamp(col[2] * 0.72))
                        px[tx, ty] = (
                            max(px[tx, ty][0], tc[0]),
                            max(px[tx, ty][1], tc[1]),
                            max(px[tx, ty][2], tc[2]),
                        )

        # Rainbow-accented foreground message with crisp outline
        font_name = "5x7" if measure_text(label, "5x7") <= w - 4 else "3x5"
        fh = 7 if font_name == "5x7" else 5
        text_c = (255, 255, 255) if i % 4 != 2 else _hsv_to_rgb(t + 0.12, 0.6, 1.0)
        _draw_outlined_text(px, w, h, label, 0, (h - fh) // 2, text_c, font_name, align="center", box_width=w)

        frames.append(img)
    return frames, 85


def _anim_vacuum(text: str | None, w: int, h: int) -> tuple[list[Image.Image], int]:
    label = (text or "AMBROGIO").strip().upper()
    frames: list[Image.Image] = []
    n_frames = 18
    dust_spots = [(x, 12 if (x % 2 == 0) else 13) for x in range(12, w - 4, 5)]

    for i in range(n_frames):
        phase = i / n_frames
        img = Image.new("RGB", (w, h), (2, 6, 10))
        px = img.load()
        draw = ImageDraw.Draw(img)

        # Subtle clean floor line
        floor_y = h - 2
        for x in range(w):
            px[x, floor_y + 1] = (20, 42, 62)

        # Robot sweeps left -> right
        rx = int(round(-6 + phase * (w + 12)))
        ry = h - 10 if h < 32 else h - 14

        # Dust ahead of robot, sparkles behind!
        for dx, dy in dust_spots:
            if dy >= h:
                continue
            if dx > rx + 6:
                px[dx, dy] = (155, 130, 95)
            elif dx < rx - 2 and (dx + i) % 3 == 0:
                sp = (80, 240, 255) if (dx % 2 == 0) else (120, 255, 180)
                px[dx, dy - 1] = sp

        # Top text label
        font_name = "3x5"
        _draw_outlined_text(px, w, h, label[:12], 0, 1 if h < 32 else 4, (100, 235, 255), font_name, align="center", box_width=w)

        # Cute circular/low-profile robot vacuum body (Ambrogio)
        draw.rounded_rectangle([rx - 5, ry + 2, rx + 5, ry + 8], radius=3, fill=(45, 55, 72), outline=(145, 165, 190))
        # Animated cyan/emerald status LED strip
        led_c = _hsv_to_rgb(0.48 + 0.08 * math.sin(phase * 4.0 * math.pi), 0.9, 1.0)
        for lx in range(rx - 3, rx + 4):
            if 0 <= lx < w and 0 <= ry + 4 < h:
                px[lx, ry + 4] = led_c
        # Wheels
        for wx in (rx - 3, rx + 3):
            if 0 <= wx < w and 0 <= ry + 8 < h:
                px[wx, ry + 8] = (20, 20, 25)
        # Headlight beam
        for bx in range(rx + 6, min(w, rx + 10)):
            fade = max(0.0, 1.0 - (bx - rx - 5) / 5.0)
            px[bx, floor_y] = _blend(px[bx, floor_y], (120, 240, 255), fade * 0.7)

        frames.append(img)
    return frames, 85


def _anim_window_alert(text: str | None, w: int, h: int) -> tuple[list[Image.Image], int]:
    label = (text or "FINESTRA").strip().upper()
    frames: list[Image.Image] = []
    n_frames = 16
    for i in range(n_frames):
        phase = i / n_frames
        img = Image.new("RGB", (w, h), (4, 10, 22))
        px = img.load()

        # Flowing icy-cyan wind streams
        for band in range(3):
            base_y = 2 + band * (h // 3)
            for x in range(w):
                wy = int(round(base_y + math.sin(x * 0.22 - phase * 4.0 * math.pi + band * 1.4) * 1.6))
                if 0 <= wy < h:
                    streak = ((x - i * 3 + band * 9) % 18)
                    if streak < 9:
                        fade = 1.0 - streak / 9.0
                        wc = (_clamp(30 * fade), _clamp(190 * fade), _clamp(255 * fade))
                        px[x, wy] = _blend(px[x, wy], wc, 0.9)

        # Pulsing amber top/bottom warning dots
        if i % 2 == 0:
            for x in range(0, w, 4):
                px[x, 0] = (255, 165, 30)
                px[x, h - 1] = (255, 165, 30)

        # Drifting cyan snowflake/breeze speck
        for k in range(3):
            lx = (i * 5 + k * 21) % w
            ly = int(round(4 + (k * 4 + math.sin(phase * 2 * math.pi + k) * 2) % max(1, h - 6)))
            px[lx, ly] = (210, 245, 255)

        font_name = "5x7" if measure_text(label, "5x7") <= w - 4 else "3x5"
        fh = 7 if font_name == "5x7" else 5
        _draw_outlined_text(px, w, h, label, 0, (h - fh) // 2, (255, 255, 255), font_name, align="center", box_width=w)
        frames.append(img)
    return frames, 90


def _anim_aurora(text: str | None, w: int, h: int) -> tuple[list[Image.Image], int]:
    frames: list[Image.Image] = []
    n_frames = 18
    for i in range(n_frames):
        phase = i / n_frames
        img = Image.new("RGB", (w, h), (0, 0, 0))
        px = img.load()
        for y in range(h):
            ny = y / max(1, h - 1)
            for x in range(w):
                nx = x / max(1, w - 1)
                wave = (
                    math.sin(nx * 5.0 + phase * 2.0 * math.pi)
                    + math.cos(ny * 3.5 - phase * 2.0 * math.pi + nx * 2.5)
                ) * 0.5
                hue = (nx * 0.65 + wave * 0.25 + phase) % 1.0
                val = 0.55 + 0.45 * math.sin(ny * math.pi + wave)
                px[x, y] = _hsv_to_rgb(hue, 0.92, max(0.25, min(1.0, val)))

        if text:
            label = text.strip().upper()
            font_name = "5x7" if measure_text(label, "5x7") <= w - 4 else "3x5"
            fh = 7 if font_name == "5x7" else 5
            _draw_outlined_text(px, w, h, label, 0, (h - fh) // 2, (255, 255, 255), font_name, align="center", box_width=w)
        frames.append(img)
    return frames, 90


def _anim_matrix(text: str | None, w: int, h: int) -> tuple[list[Image.Image], int]:
    frames: list[Image.Image] = []
    n_frames = 18
    cols = [((c * 7) % (h + 8), 1 if c % 3 != 0 else 2, 4 + (c % 5)) for c in range(w)]
    for i in range(n_frames):
        img = Image.new("RGB", (w, h), (0, 6, 0))
        px = img.load()
        for x in range(0, w, 2):
            offset, step, trail = cols[x]
            head_y = (offset + i * step) % (h + trail + 2) - 1
            for y in range(h):
                dist = head_y - y
                if dist == 0:
                    px[x, y] = (205, 255, 205)
                elif 0 < dist <= trail:
                    fade = 1.0 - dist / (trail + 1.0)
                    px[x, y] = (0, _clamp(230 * fade), _clamp(35 * fade))

        if text:
            label = text.strip().upper()
            font_name = "5x7" if measure_text(label, "5x7") <= w - 4 else "3x5"
            fh = 7 if font_name == "5x7" else 5
            _draw_outlined_text(px, w, h, label, 0, (h - fh) // 2, (235, 255, 235), font_name, align="center", box_width=w)
        frames.append(img)
    return frames, 80


_ANIMATORS = {
    "doorbell": _anim_doorbell,
    "on_air": _anim_on_air,
    "fireworks": _anim_fireworks,
    "vacuum": _anim_vacuum,
    "window_alert": _anim_window_alert,
    "aurora": _anim_aurora,
    "matrix": _anim_matrix,
}


def render_animation_frames(
    animation: str,
    text: str | None = None,
    width: int = 64,
    height: int = 16,
    speed: float = 1.0,
) -> tuple[list[Image.Image], int]:
    """Generate RGB frames and frame duration (ms) for a named pixel-art animation."""
    key = (animation or "fireworks").strip().lower().replace("-", "_")
    if key not in _ANIMATORS:
        raise ValueError(
            f"Unsupported animation {animation!r}. Valid options: {ANIMATION_NAMES}"
        )
    frames, base_ms = _ANIMATORS[key](text, width, height)
    clamped_speed = max(0.4, min(2.5, float(speed or 1.0)))
    duration_ms = max(40, min(300, int(round(base_ms / clamped_speed))))
    return frames, duration_ms


def encode_gif_bytes(
    frames: list[Image.Image],
    duration_ms: int = 85,
    max_colors: int = 48,
) -> bytes:
    """Encode RGB frames into a crisp, compact, looping animated GIF."""
    if not frames:
        raise ValueError("frames must not be empty")
    pal_frames = [
        frame.convert("RGB").quantize(
            colors=max_colors,
            method=Image.Quantize.FASTOCTREE,
            dither=Image.Dither.NONE,
        )
        for frame in frames
    ]
    buf = BytesIO()
    pal_frames[0].save(
        buf,
        format="GIF",
        save_all=True,
        append_images=pal_frames[1:],
        duration=max(40, int(duration_ms)),
        loop=0,
        disposal=2,
        optimize=False,
    )
    return buf.getvalue()


def render_animation_storyboard(
    items: list[tuple[str, str | None]] | None = None,
    width: int = 64,
    height: int = 16,
    scale: int = 4,
) -> Image.Image:
    """Render 4 evenly spaced LED keyframes per animation for visual review."""
    if items is None:
        items = [
            ("doorbell", "CITOFONO!"),
            ("on_air", "ON AIR"),
            ("fireworks", "CIAO SIMONA!"),
            ("vacuum", "AMBROGIO"),
            ("window_alert", "ARIA UFFICIO"),
            ("aurora", "BENVENUTI"),
            ("matrix", "HOME OS"),
        ]

    kf_count = 4
    margin_x = 16
    margin_y = 16
    label_h = 20
    gap_x = 10
    gap_y = 14

    rows: list[tuple[str, list[Image.Image]]] = []
    for anim_name, label in items:
        frames, dur_ms = render_animation_frames(anim_name, text=label, width=width, height=height)
        gif_size = len(encode_gif_bytes(frames, duration_ms=dur_ms))
        idxs = [int(round(k * (len(frames) - 1) / (kf_count - 1))) for k in range(kf_count)]
        previews = [render_led_preview_image(frames[idx], scale=scale, padding=4) for idx in idxs]
        title = f"{anim_name.upper()}  ({len(frames)} frame, {dur_ms}ms, {gif_size/1024:.1f} KB)"
        rows.append((title, previews))

    card_w = rows[0][1][0].width
    card_h = rows[0][1][0].height
    total_w = margin_x * 2 + kf_count * card_w + (kf_count - 1) * gap_x
    total_h = margin_y * 2 + len(rows) * (label_h + card_h) + (len(rows) - 1) * gap_y

    sheet = Image.new("RGB", (total_w, total_h), (12, 14, 20))
    draw = ImageDraw.Draw(sheet)

    y = margin_y
    for title, previews in rows:
        draw.text((margin_x, y + 2), title, fill=(190, 210, 230))
        x = margin_x
        for prev in previews:
            sheet.paste(prev, (x, y + label_h))
            x += card_w + gap_x
        y += label_h + card_h + gap_y
    return sheet
