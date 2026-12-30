#!/usr/bin/env python3
"""Standalone CLI to scan, preview offline, and test-send frames to LED Action panels.

Examples:
    python tools/test_panel.py preview --demo-sheet --out demo_sheet.png
    python tools/test_panel.py preview --type weather --icon rain --value "14°" --subtitle "UR 82%" --out meteo.png
    python tools/test_panel.py scan
    python tools/test_panel.py send --address AA:BB:CC:DD:EE:FF --text "CIAO HA!" --native-scroll
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw

from custom_components.ledaction.animations import (
    encode_gif_bytes,
    render_animation_frames,
    render_animation_storyboard,
)
from custom_components.ledaction.ble_client import LedActionBleClient
from custom_components.ledaction.const import ANIMATION_NAMES, DEVICE_NAME_MARKER, SERVICE_UUID
from custom_components.ledaction.renderer import (
    image_to_png_bytes,
    parse_color,
    render_led_preview_image,
    render_led_preview_png,
    render_page,
)

DEMO_PAGES: list[tuple[str, str, dict]] = [
    (
        "1. OROLOGIO + DATA + BARRA GIORNO",
        "clock",
        {
            "now": datetime(2026, 12, 30, 17, 42, 0),
            "color": "#FFFFFF",
            "accent_color": "#00D7FF",
            "show_date": True,
            "show_day_bar": True,
        },
    ),
    (
        "2. OROLOGIO + TEMPERATURA CASA",
        "clock_temp",
        {
            "now": datetime(2026, 12, 30, 17, 42, 0),
            "value": "21.4°",
            "raw_value": 21.4,
            "color": "#FFFFFF",
        },
    ),
    (
        "3. METEO (ICONA + TEMP + UMIDITA)",
        "weather",
        {
            "icon": "partly_cloudy",
            "value": "14°",
            "raw_value": 14.0,
            "subtitle": "UR 68%",
        },
    ),
    (
        "4. SENSORE FOTOVOLTAICO",
        "sensor",
        {
            "icon": "solar",
            "label": "SOLARE",
            "value": "3.2kW",
            "raw_value": 3.2,
            "color": "#FFD700",
        },
    ),
    (
        "5. DOPPIO SENSORE (PV / CONSUMI)",
        "dual_sensor",
        {
            "label": "PV",
            "value": "3.2kW",
            "color": "#FFD700",
            "label2": "USO",
            "value2": "0.9kW",
            "color2": "#00E1FF",
        },
    ),
    (
        "6. BARRA PROGRESSO (BATTERIA)",
        "progress",
        {
            "icon": "battery",
            "label": "BATT",
            "value": "78%",
            "raw_value": 78,
            "min": 0,
            "max": 100,
        },
    ),
    (
        "7. NOTIFICA / AVVISO PRIORITARIO",
        "alert",
        {
            "icon": "washing",
            "text": "LAVATRICE FINITA!",
            "color": "#FFD700",
            "accent_color": "#FF4B37",
        },
    ),
]


def build_demo_sheet(width: int = 64, height: int = 16, scale: int = 8) -> Image.Image:
    """Render all 7 info-panel layouts into a single inspection contact sheet."""
    rendered: list[tuple[str, Image.Image]] = []
    for title, ptype, data in DEMO_PAGES:
        panel_img = render_page(ptype, data, width=width, height=height)
        preview_img = render_led_preview_image(panel_img, scale=scale, padding=6)
        rendered.append((title, preview_img))

    label_h = 22
    gap_y = 14
    margin_x = 18
    margin_y = 18
    card_w = rendered[0][1].width
    card_h = rendered[0][1].height
    total_w = card_w + margin_x * 2
    total_h = margin_y * 2 + len(rendered) * (label_h + card_h) + (len(rendered) - 1) * gap_y

    sheet = Image.new("RGB", (total_w, total_h), (12, 14, 20))
    draw = ImageDraw.Draw(sheet)

    y = margin_y
    for title, prev in rendered:
        draw.text((margin_x, y + 3), title, fill=(185, 205, 225))
        sheet.paste(prev, (margin_x, y + label_h))
        y += label_h + card_h + gap_y
    return sheet


def _cmd_preview(args: argparse.Namespace) -> None:
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if args.animation_sheet:
        sheet = render_animation_storyboard(width=args.width, height=args.height, scale=max(3, min(6, args.scale)))
        sheet.save(out_path, format="PNG")
        print(f"Salvato storyboard animazioni: {out_path} ({sheet.width}x{sheet.height})")
        return
    if args.demo_sheet:
        sheet = build_demo_sheet(width=args.width, height=args.height, scale=args.scale)
        sheet.save(out_path, format="PNG")
        print(f"Salvata anteprima completa: {out_path} ({sheet.width}x{sheet.height})")
        return

    data = {
        "icon": args.icon,
        "label": args.label,
        "value": args.value,
        "raw_value": args.value,
        "subtitle": args.subtitle,
        "label2": args.label2,
        "value2": args.value2,
        "text": args.text,
        "color": args.color,
        "accent_color": args.accent_color,
        "background": args.background,
    }
    img = render_page(args.type, data, width=args.width, height=args.height, rotation=args.rotation)
    png_bytes = render_led_preview_png(img, scale=args.scale) if args.upscale else image_to_png_bytes(img)
    out_path.write_bytes(png_bytes)
    print(f"Salvato: {out_path}")


async def _cmd_scan(timeout: float) -> None:
    from bleak import BleakScanner

    print(f"Scansione BLE in corso ({timeout:.0f}s)...")
    devices = await BleakScanner.discover(timeout=timeout, return_adv=True)
    found = 0
    for _addr, (dev, adv) in devices.values():
        name = dev.name or adv.local_name or ""
        uuids = [u.lower() for u in (adv.service_uuids or [])]
        if DEVICE_NAME_MARKER in name.upper() or SERVICE_UUID in uuids:
            found += 1
            print(f"  [TROVATO] {dev.address}  nome='{name}'  RSSI={adv.rssi} dBm")
    if not found:
        print("Nessun pannello LED_BLE trovato. Assicurati che sia acceso e vicino al PC.")


async def _cmd_send(args: argparse.Namespace) -> None:
    client = LedActionBleClient(address=args.address, name="CLI Test")
    try:
        if args.power is not None:
            on = args.power.lower() in ("on", "1", "true", "yes")
            await client.async_set_power(on)
            print(f"Potenza impostata: {'ON' if on else 'OFF'}")
        if args.brightness is not None:
            await client.async_set_brightness(args.brightness)
            print(f"Luminosita impostata: {args.brightness}%")
        if args.animation:
            frames, dur_ms = render_animation_frames(
                animation=args.animation,
                text=args.text,
                width=args.width,
                height=args.height,
                speed=args.speed,
            )
            if args.rotation % 360:
                frames = [f.rotate(args.rotation % 360, expand=False) for f in frames]
            gif_bytes = encode_gif_bytes(frames, duration_ms=dur_ms)
            ms = await client.async_send_gif(gif_bytes)
            print(f"Animazione GIF '{args.animation}' ({len(gif_bytes)} B) inviata in {ms} ms")
        elif args.image:
            raw = Path(args.image).read_bytes()
            ms = await client.async_send_png(raw)
            print(f"Immagine inviata in {ms} ms")
        elif args.text:
            if args.native_scroll:
                await client.async_send_native_text(
                    text=args.text,
                    fg_rgb=parse_color(args.color, (255, 255, 255)),
                    bg_rgb=parse_color(args.background, (0, 0, 0)),
                    effect=args.effect,
                )
                print("Testo nativo scorrevole inviato!")
            else:
                img = render_page(
                    args.type,
                    {
                        "text": args.text,
                        "icon": args.icon,
                        "color": args.color,
                        "background": args.background,
                    },
                    width=args.width,
                    height=args.height,
                    rotation=args.rotation,
                )
                ms = await client.async_send_png(image_to_png_bytes(img))
                print(f"Frame testo inviato in {ms} ms")
        elif args.power is None and args.brightness is None:
            img = render_page(
                args.type,
                {
                    "icon": args.icon,
                    "label": args.label,
                    "value": args.value,
                    "raw_value": args.value,
                    "subtitle": args.subtitle,
                    "label2": args.label2,
                    "value2": args.value2,
                    "color": args.color,
                },
                width=args.width,
                height=args.height,
                rotation=args.rotation,
            )
            ms = await client.async_send_png(image_to_png_bytes(img))
            print(f"Pagina '{args.type}' inviata in {ms} ms")
    finally:
        await client.async_disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI test per pannelli LED B.K. Light Action (ACT1033/1025/1026)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_scan = sub.add_parser("scan", help="Cerca pannelli LED_BLE via Bluetooth")
    p_scan.add_argument("--timeout", type=float, default=8.0)

    p_prev = sub.add_parser("preview", help="Genera anteprima PNG offline senza Bluetooth")
    p_prev.add_argument("--demo-sheet", action="store_true", help="Genera foglio con tutti i layout")
    p_prev.add_argument("--animation-sheet", action="store_true", help="Genera storyboard di tutte le animazioni GIF")
    p_prev.add_argument("--type", default="clock")
    p_prev.add_argument("--icon", default=None)
    p_prev.add_argument("--label", default=None)
    p_prev.add_argument("--value", default="21.4°")
    p_prev.add_argument("--subtitle", default=None)
    p_prev.add_argument("--label2", default="OUT")
    p_prev.add_argument("--value2", default="12°")
    p_prev.add_argument("--text", default=None)
    p_prev.add_argument("--color", default=None)
    p_prev.add_argument("--accent-color", default=None)
    p_prev.add_argument("--background", default="#000000")
    p_prev.add_argument("--width", type=int, default=64)
    p_prev.add_argument("--height", type=int, default=16)
    p_prev.add_argument("--rotation", type=int, default=0)
    p_prev.add_argument("--scale", type=int, default=8)
    p_prev.add_argument("--no-upscale", dest="upscale", action="store_false")
    p_prev.add_argument("--out", default="preview.png")

    p_send = sub.add_parser("send", help="Invia comandi o frame al pannello via BLE")
    p_send.add_argument("--address", required=True, help="Indirizzo MAC del pannello")
    p_send.add_argument("--type", default="clock")
    p_send.add_argument("--icon", default=None)
    p_send.add_argument("--label", default=None)
    p_send.add_argument("--value", default=None)
    p_send.add_argument("--subtitle", default=None)
    p_send.add_argument("--label2", default="OUT")
    p_send.add_argument("--value2", default="--")
    p_send.add_argument("--text", default=None)
    p_send.add_argument("--color", default="#FFFFFF")
    p_send.add_argument("--background", default="#000000")
    p_send.add_argument("--native-scroll", action="store_true")
    p_send.add_argument("--effect", default="scroll_left")
    p_send.add_argument("--animation", default=None, choices=ANIMATION_NAMES)
    p_send.add_argument("--speed", type=float, default=1.0)
    p_send.add_argument("--image", default=None)
    p_send.add_argument("--power", default=None, choices=("on", "off"))
    p_send.add_argument("--brightness", type=int, default=None)
    p_send.add_argument("--width", type=int, default=64)
    p_send.add_argument("--height", type=int, default=16)
    p_send.add_argument("--rotation", type=int, default=0)

    args = parser.parse_args()
    if args.cmd == "preview":
        _cmd_preview(args)
    elif args.cmd == "scan":
        asyncio.run(_cmd_scan(args.timeout))
    elif args.cmd == "send":
        asyncio.run(_cmd_send(args))


if __name__ == "__main__":
    main()
