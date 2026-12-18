"""Vector SVG generators for North Indian, South Indian, East Indian, and Western Circular charts."""

import math
from html import escape
from typing import Any

from app.engines.astronomy.schemas import RASHIS

_PLANET_ABBR: dict[str, str] = {
    "Sun": "Su",
    "Moon": "Mo",
    "Mars": "Ma",
    "Mercury": "Me",
    "Jupiter": "Ju",
    "Venus": "Ve",
    "Saturn": "Sa",
    "Rahu": "Ra",
    "Ketu": "Ke",
    "Uranus": "Ur",
    "Neptune": "Ne",
    "Pluto": "Pl",
}

_NORTH_CENTERS: dict[int, tuple[int, int]] = {
    1: (200, 105), 2: (100, 48), 3: (48, 100),
    4: (105, 200), 5: (48, 300), 6: (100, 352),
    7: (200, 295), 8: (300, 352), 9: (352, 300),
    10: (295, 200), 11: (352, 100), 12: (300, 48),
}

_SOUTH_CELLS: dict[int, tuple[int, int]] = {
    11: (0, 0), 0: (1, 0), 1: (2, 0), 2: (3, 0),
    3: (3, 1), 4: (3, 2), 5: (3, 3), 6: (2, 3),
    7: (1, 3), 8: (0, 3), 9: (0, 2), 10: (0, 1),
}

# East Indian Bengali 3x3 fixed-rashi layout (rashi_index -> bounding rect x, y, w, h or triangle slice center)
_EAST_SIGN_CENTERS: dict[int, tuple[int, int, str]] = {
    0: (200, 62, "Ar"),    # Mesha top-center
    1: (92, 40, "Ta"),     # Vrishabha top-left-tri1
    2: (42, 92, "Ge"),     # Mithuna top-left-tri2
    3: (62, 200, "Ca"),    # Karka mid-left
    4: (42, 308, "Le"),    # Simha bot-left-tri1
    5: (92, 360, "Vi"),    # Kanya bot-left-tri2
    6: (200, 338, "Li"),   # Tula bot-center
    7: (308, 360, "Sc"),   # Vrishchika bot-right-tri1
    8: (358, 308, "Sa"),   # Dhanu bot-right-tri2
    9: (338, 200, "Cp"),   # Makara mid-right
    10: (358, 92, "Aq"),   # Kumbha top-right-tri1
    11: (308, 40, "Pi"),   # Meena top-right-tri2
}


def build_varga_houses(varga_data: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[int, list[str]], int | None]:
    """Convert a varga dictionary (`shodashavarga['D9']` etc.) into North-house & Sign-planet maps."""
    asc_rashi_idx = varga_data.get("ascendant_rashi_index")
    planets = varga_data.get("planets") or {}
    houses_planets: dict[int, list[str]] = {h: [] for h in range(1, 13)}
    signs_planets: dict[int, list[str]] = {s: [] for s in range(12)}

    for p_name, p_val in planets.items():
        if not isinstance(p_val, dict):
            continue
        r_idx = int(p_val.get("rashi_index", 0)) % 12
        abbr = _PLANET_ABBR.get(p_name, p_name[:2])
        signs_planets[r_idx].append(abbr)
        if asc_rashi_idx is not None:
            h_num = p_val.get("house") or (((r_idx - asc_rashi_idx) % 12) + 1)
            houses_planets[int(h_num)].append(abbr)

    north_houses = {
        str(h): {"rashi": RASHIS[(asc_rashi_idx + h - 1) % 12], "planets": houses_planets[h]}
        for h in (range(1, 13) if asc_rashi_idx is not None else ())
    }
    return north_houses, signs_planets, varga_data.get("ascendant_rashi_index")


def build_north_indian_svg(north_houses: dict[str, Any], title: str = "D1 Rashi") -> str:
    """Generate a Navy/Gold/Ivory vector North Indian diamond SVG chart."""
    texts: list[str] = []
    for h_num in range(1, 13):
        cx, cy = _NORTH_CENTERS[h_num]
        h_info = north_houses.get(str(h_num)) or {}
        r_name = h_info.get("rashi", "")
        r_num = str(RASHIS.index(r_name) + 1) if r_name in RASHIS else str(h_num)
        p_txt = " ".join(h_info.get("planets") or [])
        texts.append(
            f'<text x="{cx}" y="{cy - 12}" font-size="11" fill="#8b5e1a" text-anchor="middle">{r_num}</text>'
            f'<text x="{cx}" y="{cy + 6}" font-size="11.5" font-weight="bold" fill="#0f294a" text-anchor="middle">{escape(p_txt)}</text>'
        )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="320" height="320">'
        '<rect x="4" y="4" width="392" height="392" fill="#fffdf7" stroke="#0f294a" stroke-width="2.5"/>'
        '<rect x="9" y="9" width="382" height="382" fill="none" stroke="#b8860b" stroke-width="1"/>'
        '<line x1="4" y1="4" x2="396" y2="396" stroke="#b8860b" stroke-width="1.4"/>'
        '<line x1="396" y1="4" x2="4" y2="396" stroke="#b8860b" stroke-width="1.4"/>'
        '<polygon points="200,4 396,200 200,396 4,200" fill="none" stroke="#0f294a" stroke-width="1.6"/>'
        + "".join(texts)
        + f'<text x="200" y="205" font-size="11" font-weight="bold" fill="#0f294a" text-anchor="middle">{escape(title)}</text>'
        "</svg>"
    )


def build_south_indian_svg(signs_planets: dict[int, list[str]], asc_rashi_idx: int | None, title: str = "South Indian") -> str:
    """Generate a Navy/Gold/Ivory vector South Indian 4x4 SVG chart."""
    cells: list[str] = []
    for r_idx, (col, row) in _SOUTH_CELLS.items():
        x, y = col * 100, row * 100
        labels = list(signs_planets.get(r_idx, []))
        if asc_rashi_idx == r_idx:
            labels.insert(0, "Asc")
        cells.append(
            f'<rect x="{x}" y="{y}" width="100" height="100" fill="#fffdf7" stroke="#0f294a" stroke-width="1.5"/>'
            f'<text x="{x + 7}" y="{y + 16}" font-size="10" fill="#8b5e1a">{escape(RASHIS[r_idx][:3])}</text>'
            f'<text x="{x + 50}" y="{y + 56}" font-size="11" font-weight="bold" fill="#0f294a" text-anchor="middle">{escape(" ".join(labels))}</text>'
        )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="320" height="320">'
        + "".join(cells)
        + '<rect x="100" y="100" width="200" height="200" fill="#fef9ee" stroke="#b8860b" stroke-width="1.5"/>'
        + f'<text x="200" y="195" font-size="13" font-weight="bold" fill="#0f294a" text-anchor="middle">{escape(title)}</text>'
        + '<text x="200" y="216" font-size="10.5" fill="#8b5e1a" text-anchor="middle">South Indian</text>'
        "</svg>"
    )


def build_east_indian_svg(signs_planets: dict[int, list[str]], asc_rashi_idx: int | None, title: str = "East Indian") -> str:
    """Generate a vector East Indian (Bengali/Maithili) fixed-sign SVG chart."""
    texts: list[str] = []
    for r_idx, (cx, cy, s_abbr) in _EAST_SIGN_CENTERS.items():
        labels = list(signs_planets.get(r_idx, []))
        if asc_rashi_idx == r_idx:
            labels.insert(0, "Asc")
        texts.append(
            f'<text x="{cx}" y="{cy - 8}" font-size="9" fill="#8b5e1a" text-anchor="middle">{s_abbr}</text>'
            f'<text x="{cx}" y="{cy + 7}" font-size="10" font-weight="bold" fill="#0f294a" text-anchor="middle">{escape(" ".join(labels[:4]))}</text>'
        )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="320" height="320">'
        '<rect x="4" y="4" width="392" height="392" fill="#fffdf7" stroke="#0f294a" stroke-width="2.5"/>'
        '<line x1="134" y1="4" x2="134" y2="396" stroke="#b8860b" stroke-width="1.4"/>'
        '<line x1="266" y1="4" x2="266" y2="396" stroke="#b8860b" stroke-width="1.4"/>'
        '<line x1="4" y1="134" x2="396" y2="134" stroke="#b8860b" stroke-width="1.4"/>'
        '<line x1="4" y1="266" x2="396" y2="266" stroke="#b8860b" stroke-width="1.4"/>'
        '<line x1="4" y1="4" x2="134" y2="134" stroke="#0f294a" stroke-width="1.3"/>'
        '<line x1="396" y1="4" x2="266" y2="134" stroke="#0f294a" stroke-width="1.3"/>'
        '<line x1="4" y1="396" x2="134" y2="266" stroke="#0f294a" stroke-width="1.3"/>'
        '<line x1="396" y1="396" x2="266" y2="266" stroke="#0f294a" stroke-width="1.3"/>'
        '<rect x="134" y="134" width="132" height="132" fill="#fef9ee" stroke="#0f294a" stroke-width="1.5"/>'
        + "".join(texts)
        + f'<text x="200" y="195" font-size="12" font-weight="bold" fill="#0f294a" text-anchor="middle">{escape(title)}</text>'
        + '<text x="200" y="214" font-size="10" fill="#8b5e1a" text-anchor="middle">East Indian</text>'
        "</svg>"
    )


def build_western_circular_svg(western_data: dict[str, Any], title: str = "Western Tropical") -> str:
    """Generate a vector 12-zodiac circular wheel SVG from tropical planet longitudes."""
    chart = western_data.get("natal_chart") or western_data.get("chart") or western_data
    planets = chart.get("planets") or {}
    segments: list[str] = []
    for idx in range(12):
        angle = math.radians(idx * 30.0)
        x1 = 200 + 135 * math.cos(angle)
        y1 = 200 - 135 * math.sin(angle)
        x2 = 200 + 185 * math.cos(angle)
        y2 = 200 - 185 * math.sin(angle)
        segments.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#b8860b" stroke-width="1.2"/>')
        mid_ang = math.radians(idx * 30.0 + 15.0)
        lx = 200 + 160 * math.cos(mid_ang)
        ly = 200 - 160 * math.sin(mid_ang) + 4
        segments.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" font-size="10" font-weight="bold" fill="#0f294a" text-anchor="middle">{RASHIS[idx][:3]}</text>'
        )

    planet_marks: list[str] = []
    for p_name, p_info in planets.items():
        if not isinstance(p_info, dict) or p_info.get("longitude") is None:
            continue
        lon = float(p_info["longitude"])
        ang = math.radians(lon)
        px = 200 + 108 * math.cos(ang)
        py = 200 - 108 * math.sin(ang)
        dx = 200 + 134 * math.cos(ang)
        dy = 200 - 134 * math.sin(ang)
        abbr = _PLANET_ABBR.get(p_name, p_name[:2])
        planet_marks.append(
            f'<line x1="{dx:.1f}" y1="{dy:.1f}" x2="{px:.1f}" y2="{py:.1f}" stroke="#0f294a" stroke-width="1"/>'
            f'<text x="{px:.1f}" y="{py + 3:.1f}" font-size="9.5" font-weight="bold" fill="#7c2d12" text-anchor="middle">{abbr}</text>'
        )

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="320" height="320">'
        '<circle cx="200" cy="200" r="185" fill="#fffdf7" stroke="#0f294a" stroke-width="2.5"/>'
        '<circle cx="200" cy="200" r="135" fill="#fefcf6" stroke="#b8860b" stroke-width="1.5"/>'
        '<circle cx="200" cy="200" r="70" fill="#fef9ee" stroke="#0f294a" stroke-width="1.2"/>'
        + "".join(segments)
        + "".join(planet_marks)
        + f'<text x="200" y="196" font-size="11" font-weight="bold" fill="#0f294a" text-anchor="middle">{escape(title)}</text>'
        + '<text x="200" y="212" font-size="9.5" fill="#8b5e1a" text-anchor="middle">360° Zodiac Wheel</text>'
        "</svg>"
    )
