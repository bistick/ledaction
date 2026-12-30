"""Built-in crisp pixel-art icons (10x10 and 12x12) for 64x16 LED dashboards."""

from __future__ import annotations

RGB = tuple[int, int, int]

# Color palettes for icons
_WEATHER_PALETTE: dict[str, RGB] = {
    "Y": (255, 200, 0),    # bright sun yellow
    "O": (255, 130, 0),    # warm ray orange
    "W": (225, 232, 240),  # cloud white
    "G": (140, 155, 175),  # cloud shade grey
    "B": (60, 165, 255),   # raindrop blue
    "C": (180, 235, 255),  # snow / ice cyan
    "L": (255, 235, 50),   # lightning bolt
    "M": (210, 220, 255),  # moon silver-blue
    "S": (130, 145, 210),  # star / moon shade
}

_ICON_PALETTE: dict[str, RGB] = {
    "R": (255, 55, 55),
    "O": (255, 145, 0),
    "Y": (255, 215, 0),
    "G": (45, 225, 95),
    "C": (0, 215, 240),
    "B": (65, 145, 255),
    "P": (195, 95, 255),
    "W": (240, 242, 245),
    "D": (125, 135, 150),
    "K": (255, 95, 145),
}

# Tuple of (grid_rows, palette)
ICONS: dict[str, tuple[tuple[str, ...], dict[str, RGB]]] = {
    # --- Weather (12x12) ---
    "sun": (
        (
            ".....YY.....",
            ".O...YY...O.",
            "..O.YYYY.O..",
            "...YYYYYY...",
            "..YYYYYYYY..",
            "YY.YYYYYY.YY",
            "YY.YYYYYY.YY",
            "..YYYYYYYY..",
            "...YYYYYY...",
            "..O.YYYY.O..",
            ".O...YY...O.",
            ".....YY.....",
        ),
        _WEATHER_PALETTE,
    ),
    "moon": (
        (
            ".....MM.....",
            "...MMMM..S..",
            "..MMM.......",
            ".MMM........",
            ".MMM...S....",
            "MMMM........",
            "MMMMM.......",
            ".MMMMMM..M..",
            ".MMMMMMMMM..",
            "..MMMMMMM...",
            "...MMMMM....",
            "............",
        ),
        _WEATHER_PALETTE,
    ),
    "partly_cloudy": (
        (
            "...Y...Y....",
            ".Y.YYYYY.Y..",
            "..YYYYYYY...",
            "..YYYYYYY...",
            "..YYYWWWW...",
            ".YYWWWWWWW..",
            "..WWWWWWWWW.",
            ".WWWWWWWWWW.",
            "WWWWWWWWWWWW",
            "GGGGGGGGGGGG",
            ".GGGGGGGGGG.",
            "............",
        ),
        _WEATHER_PALETTE,
    ),
    "cloud": (
        (
            "............",
            "............",
            "....WWWW....",
            "...WWWWWW...",
            "..WWWWWWWW..",
            ".WWWWWWWWWW.",
            ".WWWWWWWWWW.",
            "WWWWWWWWWWWW",
            "WWWWWWWWWWWW",
            "GGGGGGGGGGGG",
            ".GGGGGGGGGG.",
            "............",
        ),
        _WEATHER_PALETTE,
    ),
    "rain": (
        (
            "....WWWW....",
            "..WWWWWWWW..",
            ".WWWWWWWWWW.",
            "WWWWWWWWWWWW",
            "GGGGGGGGGGGG",
            ".GGGGGGGGGG.",
            "............",
            "..B..B..B...",
            ".B..B..B....",
            "....B..B..B.",
            "...B..B..B..",
            "............",
        ),
        _WEATHER_PALETTE,
    ),
    "storm": (
        (
            "....WWWW....",
            "..WWWWWWWW..",
            ".WWWWWWWWWW.",
            "GGGGGGGGGGGG",
            ".GGGGGGGGGG.",
            ".....LLL....",
            "....LL......",
            "...LLLLL....",
            ".....LL.....",
            "....LL..B...",
            "...L...B....",
            "............",
        ),
        _WEATHER_PALETTE,
    ),
    "snow": (
        (
            "....WWWW....",
            "..WWWWWWWW..",
            ".WWWWWWWWWW.",
            "WWWWWWWWWWWW",
            "GGGGGGGGGGGG",
            "............",
            "..C...C...C.",
            "............",
            "....C...C...",
            "............",
            "..C...C...C.",
            "............",
        ),
        _WEATHER_PALETTE,
    ),
    "fog": (
        (
            "............",
            "...GGGGGG...",
            "..GGGGGGGG..",
            "............",
            ".WWWWWWWWWW.",
            "............",
            "GGGGGGGGGGGG",
            "............",
            ".WWWWWWWWWW.",
            "............",
            "..GGGGGGGG..",
            "............",
        ),
        _WEATHER_PALETTE,
    ),
    # --- Sensors / Smart Home (10x10) ---
    "clock": (
        (
            "..WWWWWW..",
            ".W......W.",
            "W...C....W",
            "W...C....W",
            "W...CCC..W",
            "W........W",
            "W........W",
            ".W......W.",
            "..WWWWWW..",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "thermometer": (
        (
            "....WW....",
            "...W..W...",
            "...W..W...",
            "...WR.W...",
            "...WR.W...",
            "...WR.W...",
            "..WRRRW...",
            "..WRRRW...",
            "...RRR....",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "humidity": (
        (
            "....CC....",
            "...CCCC...",
            "..CC..CC..",
            "..C.W..C..",
            ".CC.W..CC.",
            ".CCCCCCCC.",
            ".CCCCCCCC.",
            "..CCCCCC..",
            "...CCCC...",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "solar": (
        (
            "....YY....",
            ".Y.YYYY.Y.",
            "..YYYYYY..",
            "..YYYYYY..",
            ".Y.YYYY.Y.",
            "....YY....",
            "..BBBBBB..",
            ".B.B.B.B..",
            "BBBBBBBBBB",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "power": (
        (
            ".....YY...",
            "....YY....",
            "...YY.....",
            "..YY......",
            ".YYYYYYY..",
            ".....YY...",
            "....YY....",
            "...YY.....",
            "..YY......",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "battery": (
        (
            "WWWWWWWW..",
            "WGGGGGGWW.",
            "WGGGGGGWW.",
            "WGGGGGGWW.",
            "WGGGGGGWW.",
            "WGGGGGGWW.",
            "WGGGGGGWW.",
            "WWWWWWWW..",
            "..........",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "home": (
        (
            "....RR....",
            "...RRRR...",
            "..RR..RR..",
            ".RR.WW.RR.",
            "RR.WWWW.RR",
            "..W....W..",
            "..W.YY.W..",
            "..W.YY.W..",
            "..WWWWWW..",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "car": (
        (
            "..........",
            "..CCCCCC..",
            ".CWWWWWWC.",
            "CCCCCCCCCC",
            "CYYCCCCYYC",
            "CCCCCCCCCC",
            ".WW....WW.",
            ".WW....WW.",
            "..........",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "wifi": (
        (
            "..........",
            ".CCCCCCCC.",
            "C........C",
            "..CCCCCC..",
            ".C......C.",
            "...CCCC...",
            "..C....C..",
            "....CC....",
            "....CC....",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "bell": (
        (
            "....YY....",
            "...YYYY...",
            "..YYYYYY..",
            "..YYYYYY..",
            "..YYYYYY..",
            ".YYYYYYYY.",
            "YYYYYYYYYY",
            "YYYYYYYYYY",
            "...OOOO...",
            "....OO....",
        ),
        _ICON_PALETTE,
    ),
    "alert": (
        (
            "....RR....",
            "...RRRR...",
            "...RWRR...",
            "..RRWRRR..",
            "..RRWRRR..",
            ".RRRWRRRR.",
            ".RRRRRRRR.",
            "RRRRWRRRRR",
            "RRRRRRRRRR",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "mail": (
        (
            "..........",
            "WWWWWWWWWW",
            "WW......WW",
            "W.W....W.W",
            "W..W..W..W",
            "W...WW...W",
            "W........W",
            "WWWWWWWWWW",
            "..........",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "calendar": (
        (
            ".RR.RR.RR.",
            "RRRRRRRRRR",
            "RRRRRRRRRR",
            "WWWWWWWWWW",
            "W.D.D.D..W",
            "W.D.R.D..W",
            "W.D.D.D..W",
            "WWWWWWWWWW",
            "..........",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "trash": (
        (
            "...GGGG...",
            ".GGGGGGGG.",
            "..W.W.W...",
            "..W.W.W...",
            "..W.W.W...",
            "..W.W.W...",
            "..W.W.W...",
            "..WWWWW...",
            "..........",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "music": (
        (
            "....PPPPPP",
            "....P....P",
            "....P....P",
            "....P....P",
            "....P..PPP",
            "..PPP..PPP",
            "..PPP..PPP",
            "..PP...PP.",
            "..........",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "youtube": (
        (
            ".RRRRRRRR.",
            "RRRRRRRRRR",
            "RRRWRRRRRR",
            "RRRWWRRRRR",
            "RRRWWWRRRR",
            "RRRWWRRRRR",
            "RRRWRRRRRR",
            "RRRRRRRRRR",
            ".RRRRRRRR.",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "heart": (
        (
            "..........",
            ".RR...RR..",
            "RRRR.RRRR.",
            "RRRRRRRRR.",
            "RRRRRRRRR.",
            ".RRRRRRR..",
            "..RRRRR...",
            "...RRR....",
            "....R.....",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "check": (
        (
            "..........",
            "........GG",
            ".......GG.",
            "......GG..",
            ".G...GG...",
            ".GG.GG....",
            "..GGG.....",
            "...G......",
            "..........",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "cross": (
        (
            "..........",
            ".RR....RR.",
            "..RR..RR..",
            "...RRRR...",
            "....RR....",
            "...RRRR...",
            "..RR..RR..",
            ".RR....RR.",
            "..........",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "washing": (
        (
            "WWWWWWWWWW",
            "W.C.D..D.W",
            "WWWWWWWWWW",
            "W..CCCC..W",
            "W.C....C.W",
            "W.C.BB.C.W",
            "W.CBBBB.CW",
            "W..CCCC..W",
            "WWWWWWWWWW",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "arrow_up": (
        (
            "....GG....",
            "...GGGG...",
            "..GGGGGG..",
            ".GG.GG.GG.",
            "GG..GG..GG",
            "....GG....",
            "....GG....",
            "....GG....",
            "....GG....",
            "..........",
        ),
        _ICON_PALETTE,
    ),
    "arrow_down": (
        (
            "....RR....",
            "....RR....",
            "....RR....",
            "....RR....",
            "RR..RR..RR",
            ".RR.RR.RR.",
            "..RRRRRR..",
            "...RRRR...",
            "....RR....",
            "..........",
        ),
        _ICON_PALETTE,
    ),
}

# Map Home Assistant weather.* condition strings to icon names
WEATHER_STATE_TO_ICON: dict[str, str] = {
    "sunny": "sun",
    "clear-night": "moon",
    "partlycloudy": "partly_cloudy",
    "cloudy": "cloud",
    "rainy": "rain",
    "pouring": "rain",
    "lightning": "storm",
    "lightning-rainy": "storm",
    "snowy": "snow",
    "snowy-rainy": "snow",
    "hail": "snow",
    "fog": "fog",
    "windy": "fog",
    "windy-variant": "partly_cloudy",
    "exceptional": "alert",
}


def weather_icon_for_state(state: str | None) -> str:
    """Return best icon name for a Home Assistant weather entity state."""
    if not state:
        return "partly_cloudy"
    return WEATHER_STATE_TO_ICON.get(str(state).strip().lower(), "partly_cloudy")


def icon_size(name: str) -> tuple[int, int]:
    """Return (width, height) of an icon."""
    entry = ICONS.get(name)
    if entry is None:
        return (0, 0)
    rows = entry[0]
    return (len(rows[0]), len(rows))


def draw_icon(
    pixels: object,
    width: int,
    height: int,
    name: str,
    x: int,
    y: int,
    tint: RGB | None = None,
) -> int:
    """Draw a pixel-art icon at (x, y) and return its pixel width."""
    entry = ICONS.get(name)
    if entry is None:
        return 0
    rows, palette = entry
    iw = len(rows[0])
    for ry, row in enumerate(rows):
        py = y + ry
        if 0 <= py < height:
            for rx, sym in enumerate(row):
                if sym == ".":
                    continue
                px = x + rx
                if 0 <= px < width:
                    color = tint if (tint is not None and sym not in ("W", "D")) else palette.get(sym, (255, 255, 255))
                    pixels[px, py] = color  # type: ignore[index]
    return iw
