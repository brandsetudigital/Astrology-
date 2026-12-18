"""Unit and API tests for Phase 2-3 Astronomy & Astrology engines."""

from datetime import date, datetime, time

import pytest
from httpx import AsyncClient

from app.core.enums import BirthTimeAccuracy
from app.engines.astronomy import AstroBirthInput, AyanamsaMode, astronomy_engine
from app.modules.users.models import User
from tests.conftest import auth_headers


def test_j2000_reference_julian_day_and_lahiri_ayanamsa() -> None:
    """Validate Julian Day and Lahiri Ayanamsa against J2000.0 reference epoch."""
    chart = astronomy_engine.calculate_chart(
        AstroBirthInput(
            date_of_birth=date(2000, 1, 1),
            birth_time=time(12, 0, 0),
            birth_time_accuracy=BirthTimeAccuracy.EXACT,
            latitude=28.6139,
            longitude=77.2090,
            iana_timezone="UTC",
            ayanamsa=AyanamsaMode.LAHIRI,
        )
    )
    assert abs(chart.julian_day - 2451545.0) < 1e-4
    # Lahiri ayanamsa at J2000.0 is ~23.857 deg
    assert 23.80 < chart.ayanamsa_value < 23.90
    # Sun on 2000-01-01 12:00 UTC is in Tropical Capricorn (~280.4 deg) -> Sidereal Sagittarius (~256.5 deg)
    assert chart.planets["Sun"].rashi_name == "Sagittarius"
    assert 255.0 < chart.planets["Sun"].longitude < 258.0


def test_unknown_birth_time_omits_ascendant_without_fabrication() -> None:
    """When birth time is unknown or missing, Lagna and houses must remain omitted."""
    chart = astronomy_engine.calculate_chart(
        AstroBirthInput(
            date_of_birth=date(1990, 5, 15),
            birth_time=None,
            birth_time_accuracy=BirthTimeAccuracy.UNKNOWN,
            latitude=18.5204,
            longitude=73.8567,
            iana_timezone="Asia/Kolkata",
        )
    )
    assert chart.birth_time_known is False
    assert chart.ascendant_longitude is None
    assert chart.ascendant_rashi is None
    assert chart.houses == []
    assert "Moon" in chart.planets


async def test_all_individual_astrology_endpoints(
    client: AsyncClient,
    astrologer_user: User,
) -> None:
    """Verify all Phase 2 and Phase 3 standalone astrology endpoints return structured outputs."""
    headers = await auth_headers(client, astrologer_user.email, "AstroPassword123!")

    catalog = await client.get("/api/v1/astrology/modules", headers=headers)
    assert catalog.status_code == 200
    systems = {item["system"]: item for item in catalog.json()}
    assert systems["vedic"]["implemented"] is True
    assert systems["nadi"]["implemented"] is False

    base_payload = {
        "full_name": "Arjun Mehta",
        "gender": "male",
        "date_of_birth": "1990-05-15",
        "birth_time": "08:30",
        "birth_time_accuracy": "exact",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "iana_timezone": "Asia/Kolkata",
    }

    # 1. Vedic & sub-endpoints
    vedic = await client.post("/api/v1/astrology/vedic", headers=headers, json=base_payload)
    assert vedic.status_code == 200
    v_data = vedic.json()
    assert v_data["system"] == "vedic"
    assert v_data["status"] == "completed"
    assert len(v_data["data"]["shodashavarga"]) == 16
    assert v_data["data"]["ashtakavarga"]["total_sav_bindus"] == 337
    assert "vimshottari_dasha" in v_data["data"]

    for sub in ("planet-positions", "divisional-charts", "dasha", "transits", "yogas", "doshas", "panchang"):
        r = await client.post(f"/api/v1/astrology/{sub}", headers=headers, json=base_payload)
        assert r.status_code == 200, f"{sub} failed: {r.text}"

    # 2. KP
    kp = await client.post(
        "/api/v1/astrology/kp",
        headers=headers,
        json={**base_payload, "horary_number": 108},
    )
    assert kp.status_code == 200
    assert len(kp.json()["data"]["cuspal_sub_lords"]) == 12
    assert kp.json()["data"]["horary_ascendant_longitude"] is not None

    # 3. Jaimini
    jaimini = await client.post("/api/v1/astrology/jaimini", headers=headers, json=base_payload)
    assert jaimini.status_code == 200
    assert len(jaimini.json()["data"]["chara_karakas"]) == 7
    assert jaimini.json()["data"]["arudha_lagna"] is not None

    # 4. Lal Kitab
    lk = await client.post("/api/v1/astrology/lal-kitab", headers=headers, json=base_payload)
    assert lk.status_code == 200
    assert len(lk.json()["data"]["fixed_house_chart"]) == 12

    # 5. Western
    west = await client.post("/api/v1/astrology/western", headers=headers, json=base_payload)
    assert west.status_code == 200
    assert west.json()["data"]["big_three"]["sun_sign"] == "Taurus"
    assert "Uranus" in west.json()["data"]["natal_chart"]["planets"]

    # 6. Chinese / BaZi
    bazi = await client.post("/api/v1/astrology/chinese", headers=headers, json=base_payload)
    assert bazi.status_code == 200
    assert bazi.json()["data"]["zodiac_animal"] == "Horse"
    assert bazi.json()["data"]["four_pillars"]["hour"] is not None

    # 7. Varshphal, Prashna, Muhurat, Kundli Milan, Numerology, Nadi
    varsh = await client.post(
        "/api/v1/astrology/varshphal",
        headers=headers,
        json={**base_payload, "target_year": 2026},
    )
    assert varsh.status_code == 200
    assert varsh.json()["data"]["target_year"] == 2026

    prashna = await client.post(
        "/api/v1/astrology/prashna",
        headers=headers,
        json={"latitude": 28.6139, "longitude": 77.209, "horary_number": 45, "question": "Job change?"},
    )
    assert prashna.status_code == 200
    assert prashna.json()["data"]["kp_horary"]["horary_number"] == 45

    muhurat = await client.post(
        "/api/v1/astrology/muhurat",
        headers=headers,
        json={
            "event_type": "griha_pravesh",
            "start_date": "2026-12-01",
            "days_ahead": 5,
            "latitude": 18.5204,
            "longitude": 73.8567,
        },
    )
    assert muhurat.status_code == 200
    assert len(muhurat.json()["data"]["candidates"]) == 5

    milan = await client.post(
        "/api/v1/astrology/kundli-milan",
        headers=headers,
        json={
            "bride": {
                "full_name": "Priya",
                "date_of_birth": "1993-07-12",
                "birth_time": "10:15",
                "latitude": 19.076,
                "longitude": 72.8777,
            },
            "groom": {
                "full_name": "Arjun",
                "date_of_birth": "1990-05-15",
                "birth_time": "08:30",
                "latitude": 18.5204,
                "longitude": 73.8567,
            },
        },
    )
    assert milan.status_code == 200
    assert 0.0 <= milan.json()["data"]["total_score"] <= 36.0

    num = await client.post(
        "/api/v1/astrology/numerology",
        headers=headers,
        json={
            "full_name": "Arjun Mehta",
            "date_of_birth": "1990-05-15",
            "business_name": "ideologyby_osho",
        },
    )
    assert num.status_code == 200
    assert num.json()["data"]["lo_shu_grid"]["birth_number_moolank"] == 6

    nadi = await client.post("/api/v1/astrology/nadi", headers=headers)
    assert nadi.status_code == 200
    assert nadi.json()["status"] == "unavailable"


async def test_pandit_reading_rashi_current_future_and_upay(
    client: AsyncClient, telecaller_user: User, astrologer_user: User
) -> None:
    t_hdr = await auth_headers(client, telecaller_user.email, "TelePassword123!")
    a_hdr = await auth_headers(client, astrologer_user.email, "AstroPassword123!")
    body = {
        "full_name": "Aarav Sharma",
        "date_of_birth": "1994-11-22",
        "birth_time": "07:45:00",
        "birth_time_accuracy": "exact",
        "latitude": 26.9124,
        "longitude": 75.7873,
        "iana_timezone": "Asia/Kolkata",
        "language": "hi",
        "question": "Career aur parivar mein shanti ke upay batayein",
    }
    assert (await client.post("/api/v1/astrology/pandit-reading", headers=t_hdr, json=body)).status_code == 403
    res = await client.post("/api/v1/astrology/pandit-reading", headers=a_hdr, json=body)
    assert res.status_code == 200, res.text
    payload = res.json()
    assert payload["person_profile"]["janam_rashi"]
    assert payload["about_person"]["rashi_personality"]
    assert payload["about_person"]["core_needs"]
    assert len(payload["about_person"]["chart_highlights"]) >= 1
    assert len(payload["past_life"]) >= 1
    assert len(payload["current_life"]["life_cards"]) == 4
    assert len(payload["future_outlook"]["horizons"]) == 4
    assert len(payload["issues_and_remedies"]["remedies"]) >= 3

    pdf_res = await client.post("/api/v1/astrology/pandit-reading/pdf", headers=a_hdr, json=body)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF")


async def test_date_only_pandit_reading_handles_birth_place_and_missing_time(
    client: AsyncClient, astrologer_user: User, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "GEOCODING_PROVIDER", "local_gazetteer")
    headers = await auth_headers(client, astrologer_user.email, "AstroPassword123!")
    url = "/api/v1/astrology/pandit-reading"
    birth = {"full_name": "परीक्षण व्यक्ति", "date_of_birth": "2000-01-01", "birth_place": "Jaipur"}
    response = await client.post(url, headers=headers, json=birth)
    assert response.status_code == 200, response.text
    reading = response.json()
    assert reading["person_profile"]["birth_time_accuracy"] == "unknown"
    assert reading["person_profile"]["birth_time"] is None
    assert reading["person_profile"]["birth_place"] == "Jaipur"
    assert "chart_layouts" not in reading["person_profile"]
    assert "active_mahadasha" not in reading["current_life"]
    assert len(reading["current_life"]["life_cards"]) == 3
    assert reading["issues_and_remedies"]["daily_habits"]
    assert reading["future_outlook"]["horizons"]

    changed_sign = await client.post(url, headers=headers, json={**birth, "date_of_birth": "2000-01-02", "language": "en"})
    assert changed_sign.status_code == 200, changed_sign.text
    assert changed_sign.json()["person_profile"]["janam_rashi"] == "Libra / Scorpio"
    assert changed_sign.json()["future_outlook"]["horizons"] == []

    chart_url = "/api/v1/astrology/kundli/chart"
    chart_birth = {**birth, "date_of_birth": "2000-01-02"}
    chart_response = await client.post(chart_url, headers=headers, json=chart_birth)
    assert chart_response.status_code == 200, chart_response.text
    chart = chart_response.json()
    assert chart["moon_signs"] == ["Libra", "Scorpio"]
    assert chart["birth_time_accuracy"] == "unknown"
    assert chart["ascendant"] is None
    assert len(chart["signs"]) == 12
    assert all("Moon" not in sign["planets"] for sign in chart["signs"])
    assert chart["moon_nakshatras"]
    assert chart["details"] is None
    assert chart["numerology"]["mulank"] == 2
    assert chart["numerology"]["lucky_numbers"] == [1, 2, 5, 7]
    assert chart["guidance"]["ratna_review"] == []
    assert all(not practice["dasha_lords"] for practice in chart["guidance"]["practices"])
    assert "past_life" not in chart

    timed_response = await client.post(chart_url, headers=headers, json={**chart_birth, "birth_time": "08:00"})
    assert timed_response.status_code == 200, timed_response.text
    timed_chart = timed_response.json()
    assert timed_chart["ascendant"]
    assert len(timed_chart["moon_signs"]) == 1
    assert timed_chart["birth_time_accuracy"] == "exact"
    details = timed_chart["details"]
    natal = details["chart"]
    assert natal["ascendant_rashi"] == timed_chart["ascendant"]
    assert len(natal["houses"]) == 12
    assert natal["houses"][0]["rashi_name"] == timed_chart["ascendant"]
    assert all(house["degree_in_rashi"] == 0 for house in natal["houses"])
    assert natal["houses"][0]["cusp_longitude"] <= natal["ascendant_longitude"] < natal["houses"][0]["cusp_longitude"] + 30
    assert [bhava["house_number"] for bhava in details["bhavas"]] == list(range(1, 13))
    for bhava in details["bhavas"]:
        assert bhava["lord_placed_in_house"] == natal["planets"][bhava["lord"]]["house"]
    assert natal["planets"]["Moon"]["rashi_name"] == timed_chart["moon_signs"][0]
    assert natal["planets"]["Moon"]["nakshatra_name"] == timed_chart["moon_nakshatras"][0]
    assert 0 <= natal["planets"]["Moon"]["degree_in_rashi"] < 30
    assert details["north_indian_svg"].startswith("<svg")
    for code in ("D9", "D10"):
        assert details["divisional_charts"][code]["svg"].startswith("<svg")
    dasha = details["vimshottari_dasha"]
    assert datetime.fromisoformat(dasha["mahadashas"][0]["start_date"]) == datetime.fromisoformat(natal["utc_datetime"])
    assert dasha["reference_datetime"] == details["gochar"]["transit_datetime_utc"]
    assert details["birth_panchang"]["tithi"]["name"]

    family_response = await client.post(
        chart_url, headers=headers, json={**chart_birth, "birth_time": "08:00", "guidance_topics": ["family"]},
    )
    assert family_response.status_code == 200, family_response.text
    practices = family_response.json()["guidance"]["practices"]
    assert any(practice["topics"] == ["family"] and practice["mantra"] == "ॐ नवग्रहेभ्यो नमः" for practice in practices)

    estimated_response = await client.post(
        chart_url, headers=headers, json={**chart_birth, "birth_time": "08:00", "birth_time_accuracy": "estimated"},
    )
    assert estimated_response.status_code == 200, estimated_response.text
    estimated_chart = estimated_response.json()
    assert estimated_chart["birth_time_accuracy"] == "estimated"
    assert estimated_chart["details"]["chart"]["ascendant_rashi"] == estimated_chart["ascendant"]

    ambiguous = await client.post(url, headers=headers, json={**birth, "birth_place": "Springfield"})
    assert ambiguous.status_code == 422
    qualified_city = await client.post(url, headers=headers, json={**birth, "birth_place": "Springfield, Missouri"})
    assert qualified_city.status_code == 200, qualified_city.text

    village_search = await client.get(
        "/api/v1/locations/search", headers=headers,
        params={"q": "gram Ameli Teh Khategaon dist. Dewas  Madhya Pradesh India"},
    )
    assert village_search.status_code == 200
    [village] = village_search.json()["results"]
    assert village["display_name"] == "Ameli, Khategaon, Dewas, Madhya Pradesh, India"
    village_birth = {
        **birth,
        "birth_place": village["display_name"],
        "latitude": village["latitude"],
        "longitude": village["longitude"],
        "iana_timezone": village["iana_timezone"],
    }
    village_reading = await client.post(url, headers=headers, json=village_birth)
    assert village_reading.status_code == 200, village_reading.text
    assert village_reading.json()["person_profile"]["birth_place"] == village["display_name"]

    pdf = await client.post(f"{url}/pdf", headers=headers, json=village_birth)
    assert pdf.status_code == 200, pdf.text
    assert pdf.content.startswith(b"%PDF")


def test_whole_sign_lagna_matches_house_1_and_bhava_table() -> None:
    """Verify House 1 sign and 12-Bhava occupants match Ascendant even near a 0-deg Rashi cusp."""
    from app.engines.life_analysis.kundli_extractor import build_bhava_analysis
    from app.modules.vedic.engine import run_vedic_module

    bi = AstroBirthInput(
        date_of_birth=date(1992, 6, 15),
        birth_time=time(10, 30, 0),
        birth_time_accuracy=BirthTimeAccuracy.EXACT,
        latitude=19.076,
        longitude=72.8777,
        iana_timezone="Asia/Kolkata",
        ayanamsa=AyanamsaMode.LAHIRI,
    )
    vm = run_vedic_module(bi)
    ch = vm.data["chart"]
    assert vm.data["lagna"] == "Leo"
    assert ch["houses"][0]["rashi_name"] == "Leo"
    bhavas = build_bhava_analysis(ch, vm.data["planetary_dignities"], "en")
    assert bhavas[0]["rashi"] == "Leo"
    for p_name, p_info in ch["planets"].items():
        h_num = p_info["house"]
        assert p_name in bhavas[h_num - 1]["occupants"]
    shadbala = vm.data["shadbala"]["planets"]
    assert shadbala["Jupiter"]["total_rupas"] > 6.5 and shadbala["Jupiter"]["meets_minimum"] is True
