"""North Indian and South Indian Kundli chart structure and server-side SVG generator."""

from datetime import UTC, datetime, time
from html import escape
from typing import Any
from zoneinfo import ZoneInfo

from app.core.enums import BirthTimeAccuracy
from app.engines.astronomy import AstroBirthInput, AyanamsaMode, astronomy_engine, normalize_deg
from app.engines.astronomy.schemas import RASHIS, AstronomyChartResult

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

# North Indian diamond chart centers for houses 1..12 in a 400x400 SVG canvas
_NORTH_HOUSE_CENTERS: dict[int, tuple[int, int]] = {
    1: (200, 105),
    2: (100, 48),
    3: (48, 100),
    4: (105, 200),
    5: (48, 300),
    6: (100, 352),
    7: (200, 295),
    8: (300, 352),
    9: (352, 300),
    10: (295, 200),
    11: (352, 100),
    12: (300, 48),
}

# South Indian fixed-sign 4x4 outer ring positions (rashi_index 0=Aries..11=Pisces -> (col, row))
_SOUTH_SIGN_CELL: dict[int, tuple[int, int]] = {
    11: (0, 0),  # Pisces
    0: (1, 0),   # Aries
    1: (2, 0),   # Taurus
    2: (3, 0),   # Gemini
    3: (3, 1),   # Cancer
    4: (3, 2),   # Leo
    5: (3, 3),   # Virgo
    6: (2, 3),   # Libra
    7: (1, 3),   # Scorpio
    8: (0, 3),   # Sagittarius
    9: (0, 2),   # Capricorn
    10: (0, 1),  # Aquarius
}


def sample_birth_day(birth: AstroBirthInput) -> list[AstronomyChartResult]:
    """Sample the local birth date when the birth time is unavailable."""
    zone = ZoneInfo(birth.iana_timezone)
    return [
        astronomy_engine.calculate_at_utc(
            datetime.combine(birth.date_of_birth, clock, tzinfo=zone).astimezone(UTC),
            latitude=birth.latitude,
            longitude=birth.longitude,
            iana_timezone=birth.iana_timezone,
            ayanamsa=birth.ayanamsa,
            house_system=birth.house_system,
            node_type=birth.node_type,
            include_outer_planets=birth.include_outer_planets,
        )
        for clock in (time.min, time(12), time.max)
    ]


def build_birth_chart(birth: AstroBirthInput, *, include_details: bool = False) -> dict[str, Any]:
    """Return chart data without life interpretations or stored customer records."""
    if include_details and birth.ayanamsa == AyanamsaMode.TROPICAL:
        birth = birth.model_copy(update={"ayanamsa": AyanamsaMode.LAHIRI})
    time_known = birth.birth_time is not None and birth.birth_time_accuracy != BirthTimeAccuracy.UNKNOWN
    charts = [astronomy_engine.calculate_chart(birth)] if time_known else sample_birth_day(birth)
    chart = charts[0]
    if time_known and not chart.birth_time_known:
        charts = sample_birth_day(birth)
        chart = charts[0]
        time_known = False
    planets = {
        name: list(dict.fromkeys(sample.planets[name].rashi_name for sample in charts))
        for name in chart.planets
    }
    ascendant = chart.ascendant_rashi if time_known else None
    result = {
        "birth_time_known": time_known,
        "birth_time_accuracy": (birth.birth_time_accuracy if time_known else BirthTimeAccuracy.UNKNOWN).value,
        "moon_signs": planets["Moon"],
        "ascendant": ascendant,
        "planets": planets,
        "signs": [
            {
                "sign": RASHIS[index], "column": column + 1, "row": row + 1,
                "planets": [name for name, options in planets.items() if options == [RASHIS[index]]],
            }
            for index, (column, row) in _SOUTH_SIGN_CELL.items()
        ],
    }
    if include_details:
        result["moon_nakshatras"] = list(dict.fromkeys(sample.planets["Moon"].nakshatra_name for sample in charts))
        result["details"] = build_birth_chart_details(birth, chart) if time_known else None
    return result


def build_birth_chart_details(birth: AstroBirthInput, chart: AstronomyChartResult) -> dict[str, Any]:
    from app.engines.life_analysis.kundli_extractor import build_bhava_analysis
    from app.modules.kp.engine import run_kp_module
    from app.modules.reports.charts.svg_charts import (
        build_east_indian_svg,
        build_north_indian_svg,
        build_south_indian_svg,
        build_varga_houses,
    )
    from app.modules.vedic.engine import build_vedic_result

    vedic = build_vedic_result(birth, chart)
    data = vedic.data
    divisional_charts = {}
    for code, varga in data["shodashavarga"].items():
        if code == "D1":
            continue
        houses, signs, ascendant = build_varga_houses(varga)
        divisional_charts[code] = {
            "name": varga["name"],
            "hindi_name": varga.get("hindi_name"),
            "traditional_purpose": varga.get("traditional_purpose"),
            "ascendant": varga["ascendant_rashi"],
            "svg": build_north_indian_svg(houses, f"{code} {varga['name']}") if ascendant is not None else None,
            "south_indian_svg": build_south_indian_svg(signs, ascendant, f"{code} {varga['name']}") if ascendant is not None else None,
            "east_indian_svg": build_east_indian_svg(signs, ascendant, f"{code} {varga['name']}") if ascendant is not None else None,
        }
    kp_data = run_kp_module(birth).data if chart.birth_time_known else None
    return {
        "chart": data["chart"],
        "bhavas": build_bhava_analysis(data["chart"], data["planetary_dignities"], "en"),
        "north_indian_svg": data["chart_layouts"]["north_indian_svg"],
        "divisional_charts": divisional_charts,
        "shodashavarga": data["shodashavarga"],
        "planetary_dignities": data["planetary_dignities"],
        "vimshottari_dasha": data["vimshottari_dasha"],
        "yogas_and_doshas": data["yogas_and_doshas"],
        "gochar": data["gochar"],
        "birth_panchang": data["birth_panchang"],
        "shadbala": data["shadbala"],
        "bhava_bala": data["bhava_bala"],
        "avakhada": data["avakhada"],
        "planetary_degrees": data["planetary_degrees"],
        "chart_views": data["chart_views"],
        "yogini_dasha": data["yogini_dasha"],
        "yogini_vimshottari_comparison": data["yogini_vimshottari_comparison"],
        "ashtakavarga": data["ashtakavarga"],
        "kp": kp_data,
    }


def build_kundli_chart_layouts(chart: AstronomyChartResult, title: str = "D1 Rashi") -> dict[str, Any]:
    """Generate structured North/South Indian chart data and inline SVG markup."""
    asc_idx = chart.ascendant_rashi_index

    houses_planets: dict[int, list[str]] = {h: [] for h in range(1, 13)}
    signs_planets: dict[int, list[str]] = {s: [] for s in range(12)}
    for p_name, p_data in chart.planets.items():
        abbr = _PLANET_ABBR.get(p_name, p_name[:2])
        label = f"{abbr}(R)" if p_data.is_retrograde and p_name not in ("Rahu", "Ketu") else abbr
        signs_planets[p_data.rashi_index].append(label)
        if asc_idx is not None:
            h_num = p_data.house or (((p_data.rashi_index - asc_idx) % 12) + 1)
            houses_planets[h_num].append(label)

    # North Indian SVG
    north_texts: list[str] = []
    for h_num in range(1, 13) if asc_idx is not None else ():
        cx, cy = _NORTH_HOUSE_CENTERS[h_num]
        rashi_num = ((asc_idx + h_num - 1) % 12) + 1
        p_text = " ".join(houses_planets[h_num])
        north_texts.append(
            f'<text x="{cx}" y="{cy - 12}" font-size="11" fill="#8b4513" text-anchor="middle">{rashi_num}</text>'
            f'<text x="{cx}" y="{cy + 6}" font-size="12" font-weight="bold" fill="#1f2937" text-anchor="middle">{escape(p_text)}</text>'
        )

    north_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="400" height="400">'
        '<rect x="4" y="4" width="392" height="392" fill="#fffdf7" stroke="#9a5b13" stroke-width="2"/>'
        '<line x1="4" y1="4" x2="396" y2="396" stroke="#9a5b13" stroke-width="1.5"/>'
        '<line x1="396" y1="4" x2="4" y2="396" stroke="#9a5b13" stroke-width="1.5"/>'
        '<polygon points="200,4 396,200 200,396 4,200" fill="none" stroke="#9a5b13" stroke-width="1.5"/>'
        + "".join(north_texts)
        + f'<text x="200" y="205" font-size="11" fill="#6b7280" text-anchor="middle">{escape(title)}</text>'
        "</svg>"
    )

    # South Indian SVG
    south_cells: list[str] = []
    for r_idx, (col, row) in _SOUTH_SIGN_CELL.items():
        x, y = col * 100, row * 100
        labels = list(signs_planets[r_idx])
        if chart.ascendant_rashi_index == r_idx:
            labels.insert(0, "Asc")
        p_text = " ".join(labels)
        south_cells.append(
            f'<rect x="{x}" y="{y}" width="100" height="100" fill="#fffdf7" stroke="#9a5b13" stroke-width="1.5"/>'
            f'<text x="{x + 6}" y="{y + 16}" font-size="10" fill="#8b4513">{escape(RASHIS[r_idx][:3])}</text>'
            f'<text x="{x + 50}" y="{y + 56}" font-size="11" font-weight="bold" fill="#1f2937" text-anchor="middle">{escape(p_text)}</text>'
        )

    south_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="400" height="400">'
        + "".join(south_cells)
        + '<rect x="100" y="100" width="200" height="200" fill="#fef9ee" stroke="#9a5b13" stroke-width="1.5"/>'
        + f'<text x="200" y="195" font-size="13" font-weight="bold" fill="#7c2d12" text-anchor="middle">{escape(title)}</text>'
        + '<text x="200" y="216" font-size="11" fill="#6b7280" text-anchor="middle">South Indian Chart</text>'
        "</svg>"
    )

    from app.modules.reports.charts.svg_charts import build_east_indian_svg

    east_svg = build_east_indian_svg(signs_planets, chart.ascendant_rashi_index, title)
    return {
        "north_indian_houses": {
            str(h): {"rashi": RASHIS[(asc_idx + h - 1) % 12], "planets": houses_planets[h]}
            for h in (range(1, 13) if asc_idx is not None else ())
        },
        "south_indian_signs": {
            RASHIS[s]: {"is_ascendant": chart.ascendant_rashi_index == s, "planets": signs_planets[s]}
            for s in range(12)
        },
        "north_indian_svg": north_svg if asc_idx is not None else None,
        "south_indian_svg": south_svg,
        "east_indian_svg": east_svg,
    }

def build_kp_bhava_chalit(chart: AstronomyChartResult) -> dict[str, Any]:
    """Map existing KP cusps and assigned planets to the chart renderer."""
    if not chart.birth_time_known or chart.ascendant_rashi_index is None or len(chart.houses) != 12:
        return {"available": False}
    return _render_view(
        "KP Bhav Chalit", chart.ascendant_rashi_index,
        {name: {"rashi_index": planet.rashi_index, "house": planet.house}
         for name, planet in chart.planets.items()},
        "kp_placidus_cusp_starts", [h.cusp_longitude for h in chart.houses],
    )


def _render_view(
    name: str, asc: int, planets: dict[str, dict[str, Any]], method: str, cusps: list[float] | None = None,
) -> dict[str, Any]:
    from app.modules.reports.charts.svg_charts import (
        build_east_indian_svg,
        build_north_indian_svg,
        build_south_indian_svg,
        build_varga_houses,
    )

    houses, signs, _ = build_varga_houses({"ascendant_rashi_index": asc, "planets": planets})
    if cusps is not None:
        for h, cusp in enumerate(cusps, 1):
            houses[str(h)]["rashi"] = RASHIS[int(cusp / 30)]
    return {
        "available": True, "name": name, "method": method, "ascendant_rashi": RASHIS[asc],
        "planets": planets, "house_cusp_longitudes": cusps, "north_indian_houses": houses,
        "north_indian_svg": build_north_indian_svg(houses, name),
        "south_indian_svg": build_south_indian_svg(signs, asc, name) if cusps is None else None,
        "east_indian_svg": build_east_indian_svg(signs, asc, name) if cusps is None else None,
    }


def build_chart_views(chart: AstronomyChartResult, gochar: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Reference-sign views and a Sripati chart using the same natal and transit planets."""
    asc = chart.ascendant_rashi_index
    if not chart.birth_time_known or asc is None:
        return {}
    natal = {name: {"rashi_index": row.rashi_index} for name, row in chart.planets.items()}
    transits = {name: {"rashi_index": RASHIS.index(row["transit_rashi"])} for name, row in gochar["planets"].items()}
    moon = chart.planets["Moon"].rashi_index
    views = {
        "Sun": _render_view("Sun Chart", chart.planets["Sun"].rashi_index, natal, "sun_sign_whole_sign"),
        "Moon": _render_view("Moon Chart", moon, natal, "moon_sign_whole_sign"),
        "Transit from Lagna": _render_view("Transit from Lagna", asc, transits, "natal_lagna_whole_sign"),
        "Transit from Moon": _render_view("Transit from Moon", moon, transits, "natal_moon_whole_sign"),
    }
    for key in ("Transit from Lagna", "Transit from Moon"):
        views[key]["reference_datetime_utc"] = gochar["transit_datetime_utc"]
    chalit = _sripati_view(chart)
    if chalit is not None:
        views["Bhav Chalit"] = chalit
    return views


def _sripati_view(chart: AstronomyChartResult) -> dict[str, Any] | None:
    """Trisect the four quadrants; boundaries lie midway between adjacent house centers."""
    asc, mc = chart.ascendant_longitude, chart.mc_longitude
    if asc is None or mc is None or chart.ascendant_rashi_index is None:
        return None
    corners = [asc, normalize_deg(mc + 180), normalize_deg(asc + 180), mc, asc]
    arcs = [(last - first) % 360 for first, last in zip(corners, corners[1:], strict=False)]
    if not all(arcs) or abs(sum(arcs) - 360) > 1e-6:
        return None
    centers = [
        normalize_deg(corner + arc * step / 3)
        for corner, arc in zip(corners, arcs, strict=False) for step in range(3)
    ]
    boundaries = [
        normalize_deg(centers[h - 1] + (center - centers[h - 1]) % 360 / 2)
        for h, center in enumerate(centers)
    ]
    placements = {
        name: {"rashi_index": row.rashi_index, "house": next(
            h + 1 for h, start in enumerate(boundaries)
            if (row.longitude - start) % 360 < (boundaries[(h + 1) % 12] - start) % 360
        )} for name, row in chart.planets.items()
    }
    view = _render_view("Bhav Chalit", chart.ascendant_rashi_index, placements, "sripati_centers_midpoint_boundaries", centers)
    view["house_center_longitudes"] = view.pop("house_cusp_longitudes")
    view["house_boundary_longitudes"] = boundaries
    view["reference"] = "https://www.astro.com/swisseph/swephprg.htm"
    return view
