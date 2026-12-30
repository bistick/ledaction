"""Page configuration dataclasses and Home Assistant state resolution."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .const import (
    CONF_BATTERY_ENTITY,
    CONF_POWER_ENTITY,
    CONF_SOLAR_ENTITY,
    CONF_TEMP_ENTITY,
    CONF_WEATHER_ENTITY,
    PAGE_TYPES,
)
from .icons import weather_icon_for_state


@dataclass
class PageConfig:
    """Normalized configuration of a single info-panel page."""

    id: str
    name: str
    type: str = "clock"
    icon: str | None = None
    label: str | None = None
    entity: str | None = None
    attribute: str | None = None
    unit: str | None = None
    decimals: int | None = None
    value: str | None = None
    subtitle: str | None = None
    color: str | None = None
    accent_color: str | None = None
    label_color: str | None = None
    icon_color: str | None = None
    background: str | None = None
    # Dual-sensor / secondary metric fields
    label2: str | None = None
    entity2: str | None = None
    attribute2: str | None = None
    unit2: str | None = None
    decimals2: int | None = None
    value2: str | None = None
    color2: str | None = None
    # Progress bar range
    min_value: float = 0.0
    max_value: float = 100.0
    # Clock options
    show_date: bool = True
    show_day_bar: bool = True
    show_seconds: bool = False
    blink_colon: bool = False
    # Text / duration / thresholds
    text: str | None = None
    duration: int | None = None
    thresholds: list[dict[str, Any]] = field(default_factory=list)
    thresholds2: list[dict[str, Any]] = field(default_factory=list)

    def referenced_entities(self) -> set[str]:
        """Return all HA entity IDs referenced by this page."""
        entities: set[str] = set()
        if self.entity:
            entities.add(self.entity)
        if self.entity2:
            entities.add(self.entity2)
        return entities

    def to_dict(self) -> dict[str, Any]:
        """Serialize back into a compact JSON/YAML-compatible dict."""
        out: dict[str, Any] = {
            "id": self.id,
            "name": self.name,
            "type": self.type,
        }
        for key in (
            "icon", "label", "entity", "attribute", "unit", "decimals",
            "value", "subtitle", "color", "accent_color", "label_color",
            "icon_color", "background", "label2", "entity2", "attribute2",
            "unit2", "decimals2", "value2", "color2", "text", "duration",
        ):
            val = getattr(self, key)
            if val is not None:
                out[key] = val
        if self.type == "progress":
            out["min"] = self.min_value
            out["max"] = self.max_value
        if self.type == "clock":
            out["show_date"] = self.show_date
            out["show_day_bar"] = self.show_day_bar
            if self.show_seconds:
                out["show_seconds"] = True
            if self.blink_colon:
                out["blink_colon"] = True
        if self.thresholds:
            out["thresholds"] = self.thresholds
        if self.thresholds2:
            out["thresholds2"] = self.thresholds2
        return out


DEFAULT_PAGES: list[dict[str, Any]] = [
    {
        "id": "orologio",
        "name": "Orologio",
        "type": "clock",
        "color": "#FFFFFF",
        "accent_color": "#00D7FF",
        "show_date": True,
        "show_day_bar": True,
    },
]


def _slugify(value: str, fallback: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "_" for ch in value).strip("_")
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned or fallback


def normalize_pages(raw_pages: list[dict[str, Any]] | None) -> list[PageConfig]:
    """Validate and normalize a list of page dicts into PageConfig objects."""
    if not raw_pages:
        raw_pages = DEFAULT_PAGES

    pages: list[PageConfig] = []
    seen_ids: set[str] = set()
    for idx, raw in enumerate(raw_pages, start=1):
        if not isinstance(raw, dict):
            continue
        ptype = str(raw.get("type", "clock")).strip().lower()
        if ptype not in PAGE_TYPES:
            ptype = "text"
        name = str(raw.get("name") or raw.get("label") or ptype.replace("_", " ").title()).strip()
        base_id = str(raw.get("id") or _slugify(name, f"page_{idx}"))
        page_id = base_id
        suffix = 2
        while page_id in seen_ids:
            page_id = f"{base_id}_{suffix}"
            suffix += 1
        seen_ids.add(page_id)

        pages.append(
            PageConfig(
                id=page_id,
                name=name,
                type=ptype,
                icon=raw.get("icon"),
                label=raw.get("label"),
                entity=raw.get("entity"),
                attribute=raw.get("attribute"),
                unit=raw.get("unit"),
                decimals=int(raw["decimals"]) if raw.get("decimals") is not None else None,
                value=str(raw["value"]) if raw.get("value") is not None else None,
                subtitle=raw.get("subtitle"),
                color=raw.get("color"),
                accent_color=raw.get("accent_color"),
                label_color=raw.get("label_color"),
                icon_color=raw.get("icon_color"),
                background=raw.get("background"),
                label2=raw.get("label2"),
                entity2=raw.get("entity2"),
                attribute2=raw.get("attribute2"),
                unit2=raw.get("unit2"),
                decimals2=int(raw["decimals2"]) if raw.get("decimals2") is not None else None,
                value2=str(raw["value2"]) if raw.get("value2") is not None else None,
                color2=raw.get("color2"),
                min_value=float(raw.get("min", raw.get("min_value", 0.0))),
                max_value=float(raw.get("max", raw.get("max_value", 100.0))),
                show_date=bool(raw.get("show_date", True)),
                show_day_bar=bool(raw.get("show_day_bar", True)),
                show_seconds=bool(raw.get("show_seconds", False)),
                blink_colon=bool(raw.get("blink_colon", False)),
                text=raw.get("text"),
                duration=int(raw["duration"]) if raw.get("duration") is not None else None,
                thresholds=list(raw.get("thresholds") or []),
                thresholds2=list(raw.get("thresholds2") or []),
            )
        )
    return pages or normalize_pages(DEFAULT_PAGES)


def build_pages_from_quick_options(options: dict[str, Any]) -> list[dict[str, Any]]:
    """Build a ready-to-use carousel from simple UI entity pickers."""
    temp_entity = options.get(CONF_TEMP_ENTITY) or None
    weather_entity = options.get(CONF_WEATHER_ENTITY) or None
    power_entity = options.get(CONF_POWER_ENTITY) or None
    solar_entity = options.get(CONF_SOLAR_ENTITY) or None
    battery_entity = options.get(CONF_BATTERY_ENTITY) or None

    pages: list[dict[str, Any]] = []
    if temp_entity:
        pages.append(
            {
                "id": "orologio_temp",
                "name": "Orologio + Temp",
                "type": "clock_temp",
                "entity": temp_entity,
                "unit": "°",
                "decimals": 1,
            }
        )
    else:
        pages.append(DEFAULT_PAGES[0].copy())

    if weather_entity:
        pages.append(
            {
                "id": "meteo",
                "name": "Meteo",
                "type": "weather",
                "entity": weather_entity,
                "attribute": "temperature",
                "unit": "°",
                "decimals": 0,
            }
        )

    if solar_entity and power_entity:
        pages.append(
            {
                "id": "energia",
                "name": "Energia",
                "type": "dual_sensor",
                "label": "PV",
                "entity": solar_entity,
                "color": "#FFD700",
                "label2": "USO",
                "entity2": power_entity,
                "color2": "#00E1FF",
            }
        )
    elif solar_entity:
        pages.append(
            {
                "id": "solare",
                "name": "Solare",
                "type": "sensor",
                "icon": "solar",
                "label": "SOLARE",
                "entity": solar_entity,
                "color": "#FFD700",
            }
        )
    elif power_entity:
        pages.append(
            {
                "id": "consumi",
                "name": "Consumi",
                "type": "sensor",
                "icon": "power",
                "label": "CASA",
                "entity": power_entity,
                "color": "#00E1FF",
            }
        )

    if battery_entity:
        pages.append(
            {
                "id": "batteria",
                "name": "Batteria",
                "type": "progress",
                "icon": "battery",
                "label": "BATT",
                "entity": battery_entity,
                "unit": "%",
                "decimals": 0,
                "min": 0,
                "max": 100,
            }
        )

    return pages


def _format_value(
    raw: Any,
    unit: str | None = None,
    decimals: int | None = None,
) -> str:
    if raw is None or str(raw).strip().lower() in ("unknown", "unavailable", "none", ""):
        return "--"
    try:
        num = float(str(raw).replace(",", "."))
    except (TypeError, ValueError):
        return f"{raw}{unit or ''}".strip()

    if decimals is not None:
        if decimals <= 0:
            formatted = f"{int(round(num))}"
        else:
            formatted = f"{num:.{decimals}f}"
    elif abs(num - round(num)) < 0.05:
        formatted = f"{int(round(num))}"
    else:
        formatted = f"{num:.1f}"

    if unit:
        # Keep tight spacing for ° and %, light/no space for short units on 64x16
        return f"{formatted}{unit}"
    return formatted


def _read_entity(
    hass: Any,
    entity_id: str | None,
    attribute: str | None = None,
) -> tuple[Any, dict[str, Any]]:
    if not hass or not entity_id:
        return (None, {})
    state_obj = hass.states.get(entity_id)
    if state_obj is None:
        return (None, {})
    attrs = dict(getattr(state_obj, "attributes", {}) or {})
    if attribute:
        return (attrs.get(attribute), attrs)
    return (getattr(state_obj, "state", None), attrs)


def _auto_unit(unit: str | None, attrs: dict[str, Any]) -> str:
    if unit is not None:
        return unit
    uom = attrs.get("unit_of_measurement")
    if not uom:
        return ""
    uom_str = str(uom).strip()
    if uom_str in ("°C", "°F"):
        return "°"
    return uom_str


def resolve_page_data(
    hass: Any,
    page: PageConfig,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Evaluate a PageConfig against live Home Assistant state into render data."""
    current_time = now or datetime.now()
    data: dict[str, Any] = {
        "now": current_time,
        "icon": page.icon,
        "label": page.label,
        "subtitle": page.subtitle,
        "color": page.color,
        "accent_color": page.accent_color,
        "label_color": page.label_color,
        "icon_color": page.icon_color,
        "background": page.background,
        "min": page.min_value,
        "max": page.max_value,
        "show_date": page.show_date,
        "show_day_bar": page.show_day_bar,
        "show_seconds": page.show_seconds,
        "blink_colon": page.blink_colon,
        "text": page.text,
        "thresholds": page.thresholds,
        "thresholds2": page.thresholds2,
    }

    if page.type == "weather" and page.entity:
        state_val, attrs = _read_entity(hass, page.entity)
        data["condition"] = state_val
        data["icon"] = page.icon or weather_icon_for_state(str(state_val) if state_val else None)
        temp_raw = attrs.get(page.attribute or "temperature")
        data["raw_value"] = temp_raw
        data["value"] = _format_value(temp_raw, page.unit or "°", page.decimals if page.decimals is not None else 0)
        if page.subtitle is None:
            hum = attrs.get("humidity")
            if hum is not None:
                data["subtitle"] = f"UR {int(round(float(hum)))}%"
            elif state_val and str(state_val).lower() not in ("unknown", "unavailable"):
                data["subtitle"] = str(state_val).replace("-", " ").upper()[:9]
        return data

    # Primary value
    if page.entity:
        raw_val, attrs = _read_entity(hass, page.entity, page.attribute)
        unit = _auto_unit(page.unit, attrs)
        data["raw_value"] = raw_val
        data["value"] = _format_value(raw_val, unit, page.decimals)
    elif page.value is not None:
        data["raw_value"] = page.value
        data["value"] = _format_value(page.value, page.unit, page.decimals)
    else:
        data["raw_value"] = None
        data["value"] = "--"

    # Secondary value (for dual_sensor)
    if page.type == "dual_sensor":
        data["label"] = page.label or "IN"
        data["label2"] = page.label2 or "OUT"
        data["color2"] = page.color2
        if page.entity2:
            raw_val2, attrs2 = _read_entity(hass, page.entity2, page.attribute2)
            unit2 = _auto_unit(page.unit2, attrs2)
            data["raw_value2"] = raw_val2
            data["value2"] = _format_value(raw_val2, unit2, page.decimals2)
        elif page.value2 is not None:
            data["raw_value2"] = page.value2
            data["value2"] = _format_value(page.value2, page.unit2, page.decimals2)
        else:
            data["raw_value2"] = None
            data["value2"] = "--"

    if page.type in ("text", "alert"):
        if not data.get("text"):
            data["text"] = data["value"] if page.entity or page.value is not None else page.name

    return data
