"""Regression fixture from the supplied consultation brief."""

from copy import deepcopy
from datetime import UTC, date, datetime, time, timedelta
from math import inf, nextafter
from zoneinfo import ZoneInfo

import pytest

from app.core.enums import BirthTimeAccuracy
from app.engines.astronomy import AstroBirthInput, astronomy_engine
from app.engines.astronomy.engine import AstronomyEngine, angular_diff
from app.engines.astronomy.schemas import AyanamsaMode, HouseSystem
from app.engines.astronomy.timezone import resolve_birth_datetime
from app.modules.numerology.engine import run_numerology_module
from app.modules.vedic.engine import (
    _directional_strength,
    compute_varga_rashi,
    compute_vimshottari_dasha,
    run_vedic_module,
)
from app.modules.vedic.validation import validate_kundli

REFERENCE = datetime(2026, 12, 15, 6, 30, tzinfo=UTC)
BIRTH = AstroBirthInput(
    date_of_birth=date(1997, 7, 10), birth_time=time(0, 50), birth_time_accuracy="unconfirmed",
    latitude=22.44, longitude=76.91, iana_timezone="Asia/Kolkata", dasha_year_days=365.25,
)


@pytest.mark.parametrize(("dob", "birth_time", "latitude", "longitude", "expected"), [
    (date(2000, 1, 1), time(12), 28.6, 77.2,
     [76.420053, 99.050123, 123.984236, 153.690279, 188.334526, 223.994032,
      256.420053, 279.050123, 303.984236, 333.690279, 8.334526, 43.994032]),
    (date(1985, 8, 1), time(18), -33.86, 151.21,
     [61.539237, 96.239565, 134.325938, 168.942421, 196.913651, 220.067791,
      241.539237, 276.239565, 314.325938, 348.942421, 16.913651, 40.067791]),
    (date(2020, 6, 1), time(0), 65.9, 10.0,
     [250.617754, 33.156494, 49.767212, 56.710521, 61.348603, 65.467445,
      70.617754, 213.156494, 229.767212, 236.710521, 241.348603, 245.467445]),
])
def test_local_kp_cusps_against_swiss(dob, birth_time, latitude, longitude, expected) -> None:
    # Synthetic cases exported with Swiss houses_ex (Krishnamurti, FLG_SIDEREAL, Placidus).
    engine = AstronomyEngine()
    engine.use_swisseph = False
    chart = engine.calculate_chart(AstroBirthInput(
        date_of_birth=dob, birth_time=birth_time, birth_time_accuracy="exact",
        latitude=latitude, longitude=longitude, iana_timezone="UTC",
        ayanamsa=AyanamsaMode.KP, house_system=HouseSystem.PLACIDUS,
    ))
    assert len(chart.houses) == 12
    assert all(abs(angular_diff(row.cusp_longitude, reference)) * 3600 < 1
               for row, reference in zip(chart.houses, expected, strict=True))


def test_classical_directional_strength_at_weak_point_opposition_and_wrap() -> None:
    assert _directional_strength(350, 350) == 0
    assert _directional_strength(170, 350) == 60
    assert _directional_strength(20, 350) == 10


def test_saptavargaja_uses_seven_unscaled_divisions(reference_vedic: dict) -> None:
    for planet in reference_vedic["shadbala"]["planets"].values():
        position = planet["sthana_breakdown"]
        points = position["saptavargaja_vargas"]
        assert set(points) == {"D1", "D2", "D3", "D7", "D9", "D12", "D30"}
        assert set(points.values()) <= {2.0, 4.0, 10.0, 15.0, 20.0, 30.0, 45.0}
        assert position["saptavargaja_bala"] == sum(points.values())
        assert position["ojayugma_bala"] in (0.0, 15.0, 30.0)


@pytest.fixture(scope="module")
def reference_vedic() -> dict:
    return run_vedic_module(BIRTH, transit_utc=REFERENCE).data


def test_supplied_reference_chart_and_dasha(reference_vedic: dict) -> None:
    vedic = reference_vedic
    chart = vedic["chart"]
    assert chart["calculation_settings"]["birth_time_accuracy"] == "estimated"
    assert datetime.fromisoformat(chart["utc_datetime"]) == datetime(1997, 7, 9, 19, 20, tzinfo=UTC)
    assert vedic["lagna"] == "Aries"
    assert chart["ascendant_longitude"] == pytest.approx(8.13, abs=0.12)
    assert vedic["janam_rashi"] == "Leo"
    assert vedic["janam_nakshatra"] == "Purva Phalguni"
    expected = {
        "Sun": (83.78, 3), "Moon": (139.96, 5), "Mars": (165.95, 6),
        "Mercury": (99.14, 4), "Jupiter": (296.75, 10), "Venus": (109.57, 4),
        "Saturn": (356.09, 12), "Rahu": (149.18, 5), "Ketu": (329.18, 11),
    }
    # The approximation tolerance covers the source table's two-decimal rounding and ephemeris differences.
    for name, (longitude, house) in expected.items():
        p = chart["planets"][name]
        assert p["longitude"] == pytest.approx(longitude, abs=0.03)
        assert p["house"] == house
        assert vedic["chart_layouts"]["north_indian_houses"][str(house)]["rashi"] == p["rashi_name"]

    dasha = vedic["vimshottari_dasha"]
    assert dasha["year_days"] == 365.25
    assert dasha["current_mahadasha"]["lord"] == "Mars"
    assert dasha["current_antardasha"]["lord"] == "Saturn"
    end = datetime.fromisoformat(dasha["current_antardasha"]["end_date"])
    assert abs(end - datetime(2027, 1, 28, tzinfo=UTC)) < timedelta(days=2)
    mars_period = next(row for row in dasha["mahadashas"] if row["lord"] == "Mars")
    mercury = next(row for row in mars_period["antardashas"] if row["lord"] == "Mercury")
    assert datetime.fromisoformat(mercury["start_date"]) == end
    assert vedic["gochar"]["planets"]["Saturn"]["house_from_natal_moon"] == 8
    for planet, sign, house in (("Saturn", "Pisces", 8), ("Jupiter", "Leo", 1), ("Rahu", "Capricorn", 6), ("Ketu", "Cancer", 12)):
        transit = vedic["gochar"]["planets"][planet]
        assert (transit["transit_rashi"], transit["house_from_natal_moon"]) == (sign, house)
    assert vedic["gochar"]["sade_sati_active"] is False

    numbers = run_numerology_module(full_name="Arjun Meena", dob=BIRTH.date_of_birth).data["dob_numbers"]
    assert (numbers["mulank"], numbers["bhagyank"]) == (1, 7)
    verdict = validate_kundli(vedic)
    assert not verdict.errors
    assert any("pada boundary" in note for note in verdict.warnings)
    later = run_vedic_module(BIRTH.model_copy(update={"birth_time": time(1, 5)}), transit_utc=REFERENCE).data
    assert vedic["nakshatra_pada"] == 2 and later["nakshatra_pada"] == 3


def test_validator_detects_inconsistent_chart(reference_vedic: dict) -> None:
    altered = deepcopy(reference_vedic)
    altered["chart"]["planets"]["Sun"]["house"] = 1
    altered["shodashavarga"]["D10"]["planets"]["Moon"]["rashi_index"] = 20
    altered["vimshottari_dasha"]["mahadashas"][0]["end_date"] = "2050-01-01T00:00:00+00:00"
    verdict = validate_kundli(altered)
    assert verdict.status == "invalid"
    assert any("Sun" in error and "house" in error for error in verdict.errors)
    assert any("D10" in error for error in verdict.errors)
    assert any("Vimshottari" in error for error in verdict.errors)


def test_unknown_time_is_partial_without_lagna() -> None:
    unknown = BIRTH.model_copy(update={"birth_time": None, "birth_time_accuracy": BirthTimeAccuracy.UNKNOWN})
    vedic = run_vedic_module(unknown, transit_utc=REFERENCE).data
    verdict = validate_kundli(vedic)
    assert verdict.status == "partial", verdict.errors
    assert vedic["lagna"] is None
    assert vedic["chart"]["houses"] == []


def test_shubham_patel_reference_chart_and_exact_dasha() -> None:
    # User-supplied independent Swiss Ephemeris reference with approximate city coordinates.
    birth = AstroBirthInput(
        date_of_birth=date(2005, 4, 14), birth_time=time(12, 25, 9),
        latitude=22.9470, longitude=79.1830, iana_timezone="Asia/Kolkata", dasha_year_days=365.25,
    )
    vedic = run_vedic_module(birth, transit_utc=REFERENCE).data
    chart = vedic["chart"]
    instant = datetime(2005, 4, 14, 6, 55, 9, tzinfo=UTC)
    assert datetime.fromisoformat(chart["utc_datetime"]) == instant
    assert chart["ascendant_longitude"] == pytest.approx(98.06156, abs=0.002)
    assert (vedic["lagna"], chart["ascendant_nakshatra"], chart["ascendant_pada"]) == ("Cancer", "Pushya", 2)
    assert vedic["shodashavarga"]["D9"]["ascendant_rashi"] == "Virgo"
    assert vedic["shodashavarga"]["D10"]["ascendant_rashi"] == "Taurus"
    for planet, expected in {
        "Sun": 0.50095, "Moon": 64.99370, "Mercury": 337.98445, "Venus": 4.12712,
        "Mars": 293.85086, "Jupiter": 168.68783, "Saturn": 86.95464,
        "Rahu": 358.92407, "Ketu": 178.92407,
    }.items():
        assert chart["planets"][planet]["longitude"] == pytest.approx(expected, abs=0.002)
    assert (vedic["janam_nakshatra"], vedic["nakshatra_pada"]) == ("Mrigashira", 4)

    dasha = vedic["vimshottari_dasha"]
    assert dasha["balance_at_birth_years"] == pytest.approx(0.8783, abs=0.0001)
    # Independent expected times from the quoted Moon longitude and proportional durations.
    # The quoted reference was rounded, and the fallback Moon differs slightly.
    day = timedelta(days=365.25)
    reference_tolerance = day * (0.0002 * 7 / (40 / 3))
    exact_jupiter = instant + day * (18 + (200 / 3 - chart["planets"]["Moon"]["longitude"]) / (40 / 3) * 7)
    assert abs(datetime.fromisoformat(dasha["current_mahadasha"]["start_date"]) - exact_jupiter) < timedelta(milliseconds=1)
    jupiter_start = instant + day * (18 + (200 / 3 - 64.99370) / (40 / 3) * 7)
    saturn_start = jupiter_start + day * (16 * 16 / 120)
    mercury_start = saturn_start + day * (16 * 19 / 120)
    mercury_sub_start = saturn_start + day * (16 * 19 / 120 * 19 / 120)
    zone = ZoneInfo("Asia/Kolkata")
    for row, lord, start, end, local_start, local_end in (
        (dasha["current_mahadasha"], "Jupiter", jupiter_start, jupiter_start + day * 16, "2024-02-29", "2040-02-29"),
        (dasha["current_antardasha"], "Saturn", saturn_start, mercury_start, "2026-04-19", "2028-10-30"),
        (dasha["current_pratyantardasha"], "Mercury", mercury_sub_start,
         mercury_sub_start + day * (16 * 19 / 120 * 17 / 120), "2026-09-12", "2027-01-21"),
        (next(a for m in dasha["mahadashas"] if m["lord"] == "Jupiter"
              for a in m["antardashas"] if a["lord"] == "Mercury"), "Mercury", mercury_start,
         mercury_start + day * (16 * 17 / 120), "2028-10-30", "2031-02-05"),
    ):
        actual_start, actual_end = (datetime.fromisoformat(row[k]) for k in ("start_date", "end_date"))
        assert row["lord"] == lord
        assert abs(actual_start - start) < reference_tolerance
        assert abs(actual_end - end) < reference_tolerance
        assert actual_start.astimezone(zone).date().isoformat() == local_start
        assert actual_end.astimezone(zone).date().isoformat() == local_end

    combos = {row["rule_id"]: row for row in vedic["yogas_and_doshas"]["evaluations"]}
    assert combos["gajakesari"]["status"] == "FORMED"
    assert combos["ruchaka"]["status"] == "FORMED"
    assert combos["kemadruma"]["status"] == "FORMED_BUT_CANCELLED"
    assert combos["mangal"]["status"] == combos["neech_bhanga"]["status"] == "NEEDS_VERIFICATION"
    assert combos["budhaditya"]["status"] == "NOT_FORMED"
    assert not validate_kundli(vedic).errors


@pytest.mark.parametrize(("division", "boundary", "before", "at"), [
    (9, 280 / 3, 3, 4),
    (9, 290 / 3, 4, 5),
    (10, 96.0, 0, 1),
    (10, 99.0, 1, 2),
])
def test_divisional_sign_boundary(division: int, boundary: float, before: int, at: int) -> None:
    assert compute_varga_rashi(nextafter(boundary, -inf), division) == before
    assert compute_varga_rashi(boundary, division) == at


def test_dst_wall_time_resolution_and_utc_entry_point() -> None:
    zone = "America/New_York"
    dob = date(2024, 11, 3)
    assert not resolve_birth_datetime(dob, time(1, 30), zone)[2]
    assert not resolve_birth_datetime(date(2024, 3, 10), time(2, 30), zone)[2]
    assert resolve_birth_datetime(dob, time(3, 30), zone)[1].hour == 8

    first = astronomy_engine.calculate_at_utc(datetime(2024, 11, 3, 5, 30, tzinfo=UTC), 40.7128, -74.0060, iana_timezone=zone)
    second = astronomy_engine.calculate_at_utc(datetime(2024, 11, 3, 6, 30, tzinfo=UTC), 40.7128, -74.0060, iana_timezone=zone)
    assert (first.local_datetime.fold, second.local_datetime.fold) == (0, 1)
    assert second.utc_datetime - first.utc_datetime == timedelta(hours=1)
    assert first.ascendant_longitude != second.ascendant_longitude


def test_vimshottari_uses_unrounded_nakshatra_boundary() -> None:
    born = datetime(2000, 1, 1, tzinfo=UTC)
    before = compute_vimshottari_dasha(nextafter(40.0, -inf), born, born)
    after = compute_vimshottari_dasha(40.0, born, born)
    assert before["birth_nakshatra_pada"] == 4
    assert after["birth_nakshatra_pada"] == 1
    assert before["birth_nakshatra_lord"] != after["birth_nakshatra_lord"]
    assert after["current_mahadasha"]["start_date"] == born.isoformat()


def test_advanced_birth_details_and_varga_views(reference_vedic: dict) -> None:
    advanced = reference_vedic
    assert advanced["avakhada"]["available"]
    assert advanced["avakhada"]["pada"] == advanced["nakshatra_pada"]
    assert len(advanced["divisional_chart_layouts"]) == 15
    assert {"Bhav Chalit", "Sun", "Moon", "Transit from Lagna", "Transit from Moon"} == set(advanced["chart_views"])
    assert advanced["chart_views"]["Transit from Moon"]["reference_datetime_utc"] == advanced["gochar"]["transit_datetime_utc"]
    assert len(advanced["chart_views"]["Bhav Chalit"]["house_boundary_longitudes"]) == 12
    assert len(advanced["ashtakavarga"]["charts"]) == 8
    assert sorted(row["rank_by_ratio"] for row in advanced["shadbala"]["planets"].values()) == list(range(1, 8))
    assert advanced["shadbala"]["verification_status"] == "approximation"
    assert len(advanced["bhava_bala"]["houses"]) == 12


def test_full_dasha_hierarchy_and_yogini_anchor() -> None:
    from app.modules.vedic.engine import compute_yogini_dasha

    birth = datetime(2000, 1, 1, tzinfo=UTC)
    # Ashwini is number one: (1 + 3) mod 8 gives Bhramari, the 4-year Yogini.
    yogini = compute_yogini_dasha(0, birth, birth, year_days=365.25)
    assert yogini["birth_period_lord"] == "Bhramari"
    assert yogini["balance_at_birth_years"] == 4
    assert yogini["mahadashas"][0]["end_date"] == (birth + timedelta(days=1461)).isoformat()
    data = compute_vimshottari_dasha(0, birth, birth, include_pratyantardashas=True)
    assert data["timeline_depth"] == 3
    for major in data["mahadashas"]:
        for minor in major["antardashas"]:
            subs = minor["pratyantardashas"]
            assert subs[0]["start_date"] == minor["start_date"]
            assert subs[-1]["end_date"] == minor["end_date"]
            assert all(a["end_date"] == b["start_date"] for a, b in zip(subs, subs[1:], strict=False))


def test_advanced_unknown_birth_time_and_optional_outer_planets() -> None:
    unknown = BIRTH.model_copy(update={"birth_time": None, "birth_time_accuracy": BirthTimeAccuracy.UNKNOWN})
    result = run_vedic_module(unknown, transit_utc=REFERENCE).data
    assert result["chart_views"] == {}
    assert result["planetary_degrees"] == {}
    assert not result["avakhada"]["available"]
    assert not result["yogini_dasha"]["available"]
    assert result["gochar"]["sade_sati_active"] is None

    outer = run_vedic_module(BIRTH.model_copy(update={"include_outer_planets": True}), transit_utc=REFERENCE).data
    assert {"Uranus", "Neptune", "Pluto"} <= outer["planetary_degrees"].keys()
    assert {"Uranus", "Neptune", "Pluto"} <= outer["gochar"]["planets"].keys()
