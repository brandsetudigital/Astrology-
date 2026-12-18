"""Thread-safe Astronomy Calculation Engine (Swiss Ephemeris with astronomy-engine fallback)."""

import math
import threading
from bisect import bisect_right
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import astronomy

from app.engines.astronomy.schemas import (
    DASHA_SEQUENCE,
    NAKSHATRAS,
    RASHI_LORDS,
    RASHIS,
    VEDIC_RASHIS,
    AstroBirthInput,
    AstronomyChartResult,
    AyanamsaMode,
    HouseCuspData,
    HouseSystem,
    NodeType,
    PlanetPositionData,
)
from app.engines.astronomy.timezone import resolve_birth_datetime

try:
    import swisseph as swe  # type: ignore[import-not-found]

    _HAS_SWISSEPH = True
except ImportError:
    swe = None
    _HAS_SWISSEPH = False

CALCULATION_REVISION = "sidereal-frame-v3"
_SWE_LOCK = threading.Lock()
_EPHE_DIR = Path(__file__).resolve().parents[3] / "ephemeris"

_BODY_MAP: dict[str, astronomy.Body] = {
    "Sun": astronomy.Body.Sun,
    "Moon": astronomy.Body.Moon,
    "Mercury": astronomy.Body.Mercury,
    "Venus": astronomy.Body.Venus,
    "Mars": astronomy.Body.Mars,
    "Jupiter": astronomy.Body.Jupiter,
    "Saturn": astronomy.Body.Saturn,
    "Uranus": astronomy.Body.Uranus,
    "Neptune": astronomy.Body.Neptune,
    "Pluto": astronomy.Body.Pluto,
}

if _HAS_SWISSEPH:
    _SWE_PLANETS: dict[str, int] = {
        "Sun": swe.SUN,
        "Moon": swe.MOON,
        "Mercury": swe.MERCURY,
        "Venus": swe.VENUS,
        "Mars": swe.MARS,
        "Jupiter": swe.JUPITER,
        "Saturn": swe.SATURN,
        "Uranus": swe.URANUS,
        "Neptune": swe.NEPTUNE,
        "Pluto": swe.PLUTO,
    }
    _SWE_SIDM: dict[AyanamsaMode, int] = {
        AyanamsaMode.LAHIRI: swe.SIDM_LAHIRI,
        AyanamsaMode.KP: swe.SIDM_KRISHNAMURTI,
        AyanamsaMode.RAMAN: swe.SIDM_RAMAN,
        AyanamsaMode.FAGAN_BRADLEY: swe.SIDM_FAGAN_BRADLEY,
    }
    _SWE_HSYS: dict[HouseSystem, bytes] = {
        HouseSystem.WHOLE_SIGN: b"W",
        HouseSystem.PLACIDUS: b"P",
        HouseSystem.EQUAL: b"E",
        HouseSystem.PORPHYRY: b"O",
    }


def normalize_deg(deg: float) -> float:
    """Wrap any angle in degrees into [0.0, 360.0)."""
    return deg % 360.0


def angular_diff(lon_a: float, lon_b: float) -> float:
    """Shortest signed angular difference lon_a - lon_b in (-180, 180]."""
    diff = (lon_a - lon_b + 180.0) % 360.0 - 180.0
    return 180.0 if diff == -180.0 else diff


def _datetime_to_astro_time(utc_dt: datetime) -> astronomy.Time:
    dt = utc_dt.astimezone(UTC)
    sec_float = dt.second + dt.microsecond / 1_000_000.0
    return astronomy.Time.Make(dt.year, dt.month, dt.day, dt.hour, dt.minute, sec_float)


def _astro_time_to_datetime(t: astronomy.Time) -> datetime:
    utc_info = t.Utc()
    whole_sec = int(utc_info.second)
    micro = int(round((utc_info.second - whole_sec) * 1_000_000))
    if micro >= 1_000_000:
        micro = 999_999
    return datetime(
        utc_info.year,
        utc_info.month,
        utc_info.day,
        utc_info.hour,
        utc_info.minute,
        whole_sec,
        micro,
        tzinfo=UTC,
    )


def _julian_day_utc(utc_dt: datetime) -> float:
    t = _datetime_to_astro_time(utc_dt)
    return float(t.ut + 2451545.0)


def _mean_obliquity_deg(jd: float) -> float:
    """Mean obliquity for calculations that explicitly use the mean equinox."""
    t = (jd - 2451545.0) / 36525.0
    return (84381.406 - 46.836769 * t - 0.0001831 * t**2 + 0.00200340 * t**3) / 3600.0


def _compute_ayanamsa_deg(jd: float, mode: AyanamsaMode) -> float:
    """Compute sidereal ayanamsa offset in degrees at Julian Day `jd`."""
    if mode == AyanamsaMode.TROPICAL:
        return 0.0

    # Julian centuries from J2000.0 (2451545.0)
    t_j2000 = (jd - 2451545.0) / 36525.0
    # General precession in ecliptic longitude (Lieske 1979): ~5028.796"/century
    precession_arcsec = 5028.796195 * t_j2000 + 1.1054348 * (t_j2000**2)
    # Lahiri ayanamsa at J2000.0 = 23° 51' 25.532" = 23.8570922°
    lahiri_j2000_deg = 23.0 + 51.0 / 60.0 + 25.532 / 3600.0
    lahiri = lahiri_j2000_deg + (precession_arcsec / 3600.0)

    if mode == AyanamsaMode.LAHIRI:
        return lahiri
    if mode == AyanamsaMode.KP:
        # Swiss Ephemeris SIDM_KRISHNAMURTI mean offset at J2000 UT.
        return 23.760240040326494 + precession_arcsec / 3600.0
    if mode == AyanamsaMode.RAMAN:
        # B.V. Raman ayanamsa is ~1°26'52" behind Lahiri
        return lahiri - (1.0 + 26.0 / 60.0 + 52.0 / 3600.0)
    if mode == AyanamsaMode.FAGAN_BRADLEY:
        # Fagan-Bradley at J2000.0 = 24° 44' 11.4"
        return (24.0 + 44.0 / 60.0 + 11.4 / 3600.0) + (precession_arcsec / 3600.0)
    return lahiri


def _mean_lunar_node_tropical_deg(jd: float) -> float:
    """Meeus Ch. 47 mean ascending lunar node longitude (deg)."""
    t = (jd - 2451545.0) / 36525.0
    omega = (
        125.0445479
        - 1934.1362891 * t
        + 0.0020754 * (t**2)
        + (t**3) / 467441.0
        - (t**4) / 60616000.0
    )
    return normalize_deg(omega)


def _true_lunar_node_tropical_deg(jd: float) -> float:
    """Approximate True Lunar Node via principal Meeus Ch. 47 nutation terms."""
    t = (jd - 2451545.0) / 36525.0
    mean_node = _mean_lunar_node_tropical_deg(jd)
    d_rad = math.radians(297.8501921 + 445267.1114034 * t)
    m_sun_rad = math.radians(357.5291092 + 35999.0502909 * t)
    m_moon_rad = math.radians(134.9633964 + 477198.8675055 * t)
    f_rad = math.radians(93.2720950 + 483202.0175233 * t)

    correction = (
        -1.4979 * math.sin(2.0 * (d_rad - f_rad))
        - 0.1500 * math.sin(m_sun_rad)
        - 0.1226 * math.sin(2.0 * d_rad)
        + 0.1176 * math.sin(2.0 * f_rad)
        - 0.0801 * math.sin(2.0 * (m_moon_rad - f_rad))
    )
    return normalize_deg(mean_node + correction)


def _tropical_body_ecliptic(
    planet: str, t: astronomy.Time
) -> tuple[float, float, float]:
    """Return (ecliptic_lon_deg, ecliptic_lat_deg, distance_au) in True Ecliptic of Date."""
    if planet == "Sun":
        pos = astronomy.SunPosition(t)
        return normalize_deg(pos.elon), pos.elat, pos.vec.Length()
    if planet == "Moon":
        pos = astronomy.EclipticGeoMoon(t)
        return normalize_deg(pos.lon), pos.lat, pos.dist

    body = _BODY_MAP[planet]
    vec_j2000 = astronomy.GeoVector(body, t, aberration=True)
    # Ecliptic accepts J2000 equatorial coordinates and rotates to true ecliptic of date.
    ec = astronomy.Ecliptic(vec_j2000)
    return normalize_deg(ec.elon), ec.elat, ec.vec.Length()


def _compute_asc_mc_tropical(
    t: astronomy.Time, lat_deg: float, lon_deg: float
) -> tuple[float, float, float, float]:
    """Return (asc_deg, mc_deg, ramc_deg, obliquity_deg) in Tropical Ecliptic of Date."""
    gast_hours = astronomy.SiderealTime(t)
    ramc_deg = normalize_deg(gast_hours * 15.0 + lon_deg)
    eps_rad = math.radians(t._etilt().tobl)
    ramc_rad = math.radians(ramc_deg)
    lat_rad = math.radians(lat_deg)

    # Midheaven (MC)
    mc_rad = math.atan2(math.sin(ramc_rad), math.cos(ramc_rad) * math.cos(eps_rad))
    mc_deg = normalize_deg(math.degrees(mc_rad))

    # Ascendant
    asc_y = math.cos(ramc_rad)
    asc_x = -(math.sin(eps_rad) * math.tan(lat_rad) + math.cos(eps_rad) * math.sin(ramc_rad))
    asc_deg = normalize_deg(math.degrees(math.atan2(asc_y, asc_x)))
    return asc_deg, mc_deg, ramc_deg, math.degrees(eps_rad)


def _placidus_cusp(
    ramc_deg: float,
    eps_deg: float,
    lat_deg: float,
    offset_deg: float,
    factor: float,
    upper: bool,
) -> float:
    """Iteratively solve Placidus house cusp longitude."""
    eps = math.radians(eps_deg)
    lat = math.radians(lat_deg)
    ra = normalize_deg(ramc_deg + offset_deg)

    for _ in range(100):
        ra_rad = math.radians(ra)
        # Exact declination on ecliptic corresponding to RA
        lon_approx = math.atan2(math.sin(ra_rad), math.cos(ra_rad) * math.cos(eps))
        decl = math.asin(math.sin(eps) * math.sin(lon_approx))
        tan_prod = math.tan(lat) * math.tan(decl)
        ad = math.degrees(math.asin(max(-1.0, min(1.0, tan_prod))))
        if upper:
            sa = 90.0 + ad
            new_ra = normalize_deg(ramc_deg + factor * sa)
        else:
            sa = 90.0 - ad
            new_ra = normalize_deg(ramc_deg + 180.0 - factor * sa)
        if abs(angular_diff(new_ra, ra)) < 1e-6:
            ra = new_ra
            break
        ra = new_ra

    ra_rad = math.radians(ra)
    lon = math.atan2(math.sin(ra_rad), math.cos(ra_rad) * math.cos(eps))
    return normalize_deg(math.degrees(lon))


def _compute_tropical_cusps(
    asc_deg: float,
    mc_deg: float,
    ramc_deg: float,
    eps_deg: float,
    lat_deg: float,
    house_system: HouseSystem,
) -> list[float]:
    """Compute 12 tropical house cusps (index 0 = House 1 .. index 11 = House 12)."""
    if house_system == HouseSystem.WHOLE_SIGN:
        start = math.floor(asc_deg / 30.0) * 30.0
        return [normalize_deg(start + i * 30.0) for i in range(12)]

    if house_system == HouseSystem.EQUAL:
        return [normalize_deg(asc_deg + i * 30.0) for i in range(12)]

    # Porphyry or polar fallback for Placidus
    if house_system == HouseSystem.PORPHYRY or abs(lat_deg) >= 90 - eps_deg:
        ic_deg = normalize_deg(mc_deg + 180.0)
        dsc_deg = normalize_deg(asc_deg + 180.0)
        q1 = (ic_deg - asc_deg) % 360.0
        q2 = (dsc_deg - ic_deg) % 360.0
        return [
            asc_deg,
            normalize_deg(asc_deg + q1 / 3.0),
            normalize_deg(asc_deg + 2.0 * q1 / 3.0),
            ic_deg,
            normalize_deg(ic_deg + q2 / 3.0),
            normalize_deg(ic_deg + 2.0 * q2 / 3.0),
            dsc_deg,
            normalize_deg(dsc_deg + q1 / 3.0),
            normalize_deg(dsc_deg + 2.0 * q1 / 3.0),
            mc_deg,
            normalize_deg(mc_deg + q2 / 3.0),
            normalize_deg(mc_deg + 2.0 * q2 / 3.0),
        ]

    # Placidus
    h11 = _placidus_cusp(ramc_deg, eps_deg, lat_deg, 30.0, 1.0 / 3.0, upper=True)
    h12 = _placidus_cusp(ramc_deg, eps_deg, lat_deg, 60.0, 2.0 / 3.0, upper=True)
    h2 = _placidus_cusp(ramc_deg, eps_deg, lat_deg, 120.0, 2.0 / 3.0, upper=False)
    h3 = _placidus_cusp(ramc_deg, eps_deg, lat_deg, 150.0, 1.0 / 3.0, upper=False)

    return [
        asc_deg,
        h2,
        h3,
        normalize_deg(mc_deg + 180.0),
        normalize_deg(h11 + 180.0),
        normalize_deg(h12 + 180.0),
        normalize_deg(asc_deg + 180.0),
        normalize_deg(h2 + 180.0),
        normalize_deg(h3 + 180.0),
        mc_deg,
        h11,
        h12,
    ]


_PADA_BOUNDARIES = tuple(index * 10 / 3 for index in range(1, 108))


def nakshatra_segment(longitude: float) -> tuple[int, int, float]:
    """Return nakshatra index, pada and elapsed arc using the same exact interval edges."""
    lon = normalize_deg(longitude)
    segment = bisect_right(_PADA_BOUNDARIES, lon)
    index, offset = divmod(segment, 4)
    return index, offset + 1, lon - index * 40 / 3


def _sign_and_nakshatra(lon_deg: float) -> tuple[int, str, str, str, float, int, str, str, int]:
    """Return Rashi and Nakshatra details for a 0..360 longitude."""
    lon = normalize_deg(lon_deg)
    rashi_idx = int(lon // 30.0) % 12
    deg_in_rashi = round(lon % 30.0, 6)

    nak_idx, pada, _ = nakshatra_segment(lon)
    nak_lord = DASHA_SEQUENCE[nak_idx % 9]

    return (
        rashi_idx,
        RASHIS[rashi_idx],
        VEDIC_RASHIS[rashi_idx],
        RASHI_LORDS[rashi_idx],
        deg_in_rashi,
        nak_idx,
        NAKSHATRAS[nak_idx],
        nak_lord,
        pada,
    )


def _find_house_for_longitude(
    lon_deg: float, cusps: list[HouseCuspData], house_system: HouseSystem, asc_rashi_idx: int | None
) -> int | None:
    """Determine 1..12 house number containing `lon_deg`."""
    if not cusps:
        return None
    if house_system == HouseSystem.WHOLE_SIGN and asc_rashi_idx is not None:
        planet_rashi = int(normalize_deg(lon_deg) // 30.0) % 12
        return ((planet_rashi - asc_rashi_idx) % 12) + 1

    lon = normalize_deg(lon_deg)
    for idx in range(12):
        start = cusps[idx].cusp_longitude
        end = cusps[(idx + 1) % 12].cusp_longitude
        if start <= end:
            if start <= lon < end:
                return idx + 1
        else:
            if lon >= start or lon < end:
                return idx + 1
    return 1


class AstronomyEngine:
    """Thread-safe astronomical computation service for all astrology modules."""

    def __init__(self) -> None:
        self.use_swisseph = _HAS_SWISSEPH
        if self.use_swisseph:
            self.engine_name = "pyswisseph"
            self.engine_version = str(getattr(swe, "__version__", "2.10"))
            with _SWE_LOCK:
                if _EPHE_DIR.exists() and any(_EPHE_DIR.glob("*.se1")):
                    swe.set_ephe_path(str(_EPHE_DIR))
        else:
            self.engine_name = "astronomy-engine"
            self.engine_version = str(getattr(astronomy, "__version__", "2.1.19"))

    def _compute_rise_set_astro(
        self, local_date: date, iana_timezone: str, lat: float, lon: float
    ) -> tuple[datetime | None, datetime | None, datetime | None, datetime | None]:
        """Compute sunrise, sunset, moonrise, and moonset for the local calendar day."""
        tz = ZoneInfo(iana_timezone)
        day_start_utc = datetime.combine(local_date, time(0, 0, 0), tzinfo=tz).astimezone(UTC)
        t0 = _datetime_to_astro_time(day_start_utc)
        obs = astronomy.Observer(lat, lon, 0.0)

        def _search(body: astronomy.Body, direction: astronomy.Direction) -> datetime | None:
            res = astronomy.SearchRiseSet(body, obs, direction, t0, 1.0)
            return _astro_time_to_datetime(res) if res is not None else None

        return (
            _search(astronomy.Body.Sun, astronomy.Direction.Rise),
            _search(astronomy.Body.Sun, astronomy.Direction.Set),
            _search(astronomy.Body.Moon, astronomy.Direction.Rise),
            _search(astronomy.Body.Moon, astronomy.Direction.Set),
        )

    def calculate_chart(self, birth_input: AstroBirthInput) -> AstronomyChartResult:
        """Calculate complete astronomical chart for birth or query coordinates."""
        local_dt, utc_dt, birth_time_known, warnings = resolve_birth_datetime(
            dob=birth_input.date_of_birth,
            birth_time=birth_input.birth_time,
            iana_timezone=birth_input.iana_timezone,
            birth_time_accuracy=birth_input.birth_time_accuracy,
        )

        return self._calculate_at_instant(birth_input, local_dt, utc_dt, birth_time_known, warnings)

    def _calculate_at_instant(
        self, birth_input: AstroBirthInput, local_dt: datetime, utc_dt: datetime,
        birth_time_known: bool, warnings: list[str],
    ) -> AstronomyChartResult:
        jd = _julian_day_utc(utc_dt)
        if self.use_swisseph:
            return self._calculate_with_swisseph(
                birth_input, local_dt, utc_dt, jd, birth_time_known, warnings
            )
        return self._calculate_with_astronomy_engine(
            birth_input, local_dt, utc_dt, jd, birth_time_known, warnings
        )

    def _calculate_with_swisseph(
        self,
        birth_input: AstroBirthInput,
        local_dt: datetime,
        utc_dt: datetime,
        jd: float,
        birth_time_known: bool,
        warnings: list[str],
    ) -> AstronomyChartResult:
        with _SWE_LOCK:
            jd_swe = jd
            flags = swe.FLG_SWIEPH | swe.FLG_SPEED
            if birth_input.ayanamsa != AyanamsaMode.TROPICAL:
                swe.set_sid_mode(_SWE_SIDM[birth_input.ayanamsa])
                ayanamsa_val = float(swe.get_ayanamsa_ex_ut(jd_swe, swe.FLG_SWIEPH)[1])
                flags |= swe.FLG_SIDEREAL
            else:
                ayanamsa_val = 0.0

            houses: list[HouseCuspData] = []
            asc_lon: float | None = None
            mc_lon: float | None = None
            asc_rashi_idx: int | None = None
            asc_rashi: str | None = None
            asc_vedic_rashi: str | None = None
            asc_nak: str | None = None
            asc_pada: int | None = None

            if birth_time_known:
                h_flag = swe.FLG_SIDEREAL if birth_input.ayanamsa != AyanamsaMode.TROPICAL else 0
                hsys = birth_input.house_system
                if hsys == HouseSystem.PLACIDUS and abs(birth_input.latitude) >= 90 - _mean_obliquity_deg(jd):
                    hsys = HouseSystem.PORPHYRY
                    warnings.append("Placidus is unavailable at polar latitude; returned Porphyry cusps.")
                cusps_raw, ascmc = swe.houses_ex(
                    jd_swe,
                    birth_input.latitude,
                    birth_input.longitude,
                    _SWE_HSYS[hsys],
                    h_flag,
                )
                asc_lon = normalize_deg(float(ascmc[0]))
                mc_lon = normalize_deg(float(ascmc[1]))
                (
                    asc_rashi_idx,
                    asc_rashi,
                    asc_vedic_rashi,
                    _,
                    _,
                    _,
                    asc_nak,
                    _,
                    asc_pada,
                ) = _sign_and_nakshatra(asc_lon)
                # Some bindings expose the unused zero index from the underlying C array.
                for idx, cusp in enumerate(cusps_raw[-12:], start=1):
                    c_lon = (
                        normalize_deg((asc_rashi_idx + idx - 1) * 30.0)
                        if birth_input.house_system == HouseSystem.WHOLE_SIGN and asc_rashi_idx is not None
                        else normalize_deg(float(cusp))
                    )
                    r_idx, r_name, _, r_lord, deg_r, *_ = _sign_and_nakshatra(c_lon)
                    houses.append(
                        HouseCuspData(
                            house_number=idx,
                            cusp_longitude=c_lon,
                            rashi_index=r_idx,
                            rashi_name=r_name,
                            rashi_lord=r_lord,
                            degree_in_rashi=deg_r,
                        )
                    )

            planet_keys = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"]
            ephemerides: dict[str, str] = {}
            if birth_input.include_outer_planets:
                planet_keys.extend(["Uranus", "Neptune", "Pluto"])

            planets: dict[str, PlanetPositionData] = {}
            for p_name in planet_keys:
                xx, actual_flags, *_ = swe.calc_ut(jd_swe, _SWE_PLANETS[p_name], flags)
                ephemerides[p_name] = "moshier" if actual_flags & swe.FLG_MOSEPH else "jpl" if actual_flags & swe.FLG_JPLEPH else "swiss"
                lon = normalize_deg(float(xx[0]))
                lat = float(xx[1])
                dist = float(xx[2])
                speed = float(xx[3])
                r_idx, r_name, v_name, r_lord, deg_r, n_idx, n_name, n_lord, pada = (
                    _sign_and_nakshatra(lon)
                )
                house_num = _find_house_for_longitude(
                    lon, houses, birth_input.house_system, asc_rashi_idx
                )
                planets[p_name] = PlanetPositionData(
                    planet=p_name,
                    longitude=lon,
                    latitude=round(lat, 6),
                    distance_au=round(dist, 6),
                    speed_longitude=round(speed, 6),
                    is_retrograde=speed < 0.0,
                    rashi_index=r_idx,
                    rashi_name=r_name,
                    vedic_rashi_name=v_name,
                    rashi_lord=r_lord,
                    degree_in_rashi=deg_r,
                    nakshatra_index=n_idx,
                    nakshatra_name=n_name,
                    nakshatra_lord=n_lord,
                    pada=pada,
                    house=house_num,
                )

            node_id = (
                swe.TRUE_NODE if birth_input.node_type == NodeType.TRUE else swe.MEAN_NODE
            )
            rahu_xx, node_flags, *_ = swe.calc_ut(jd_swe, node_id, flags)
            ephemerides["lunar_node"] = "moshier" if node_flags & swe.FLG_MOSEPH else "jpl" if node_flags & swe.FLG_JPLEPH else "swiss"
            rahu_lon = normalize_deg(float(rahu_xx[0]))
            rahu_speed = float(rahu_xx[3])
            ketu_lon = normalize_deg(rahu_lon + 180.0)
            for n_label, n_lon, n_spd in (
                ("Rahu", rahu_lon, rahu_speed),
                ("Ketu", ketu_lon, rahu_speed),
            ):
                r_idx, r_name, v_name, r_lord, deg_r, n_idx, n_name, n_lord, pada = (
                    _sign_and_nakshatra(n_lon)
                )
                house_num = _find_house_for_longitude(
                    n_lon, houses, birth_input.house_system, asc_rashi_idx
                )
                planets[n_label] = PlanetPositionData(
                    planet=n_label,
                    longitude=n_lon,
                    latitude=0.0,
                    distance_au=0.0,
                    speed_longitude=round(n_spd, 6),
                    is_retrograde=n_spd < 0.0,
                    rashi_index=r_idx,
                    rashi_name=r_name,
                    vedic_rashi_name=v_name,
                    rashi_lord=r_lord,
                    degree_in_rashi=deg_r,
                    nakshatra_index=n_idx,
                    nakshatra_name=n_name,
                    nakshatra_lord=n_lord,
                    pada=pada,
                    house=house_num,
                )

        sunrise, sunset, moonrise, moonset = self._compute_rise_set_astro(
            local_dt.date(),
            birth_input.iana_timezone,
            birth_input.latitude,
            birth_input.longitude,
        )

        if "moshier" in ephemerides.values():
            warnings.append("Swiss Ephemeris used Moshier positions for one or more bodies.")
        return AstronomyChartResult(
            engine_name=self.engine_name,
            engine_version=self.engine_version,
            calculation_settings={
                "calculation_revision": CALCULATION_REVISION,
                "latitude": birth_input.latitude,
                "longitude": birth_input.longitude,
                "ayanamsa": birth_input.ayanamsa.value,
                "house_system": birth_input.house_system.value,
                "node_type": birth_input.node_type.value,
                "birth_time_accuracy": birth_input.birth_time_accuracy.value,
                "dasha_year_days": birth_input.dasha_year_days,
                "ephemerides": ephemerides,
            },
            julian_day=jd_swe,
            utc_datetime=utc_dt,
            local_datetime=local_dt,
            iana_timezone=birth_input.iana_timezone,
            ayanamsa_mode=birth_input.ayanamsa,
            ayanamsa_value=round(ayanamsa_val, 6),
            house_system=birth_input.house_system,
            birth_time_known=birth_time_known,
            ascendant_longitude=asc_lon,
            ascendant_rashi_index=asc_rashi_idx,
            ascendant_rashi=asc_rashi,
            ascendant_vedic_rashi=asc_vedic_rashi,
            ascendant_nakshatra=asc_nak,
            ascendant_pada=asc_pada,
            mc_longitude=mc_lon,
            planets=planets,
            houses=houses,
            sunrise_utc=sunrise,
            sunset_utc=sunset,
            moonrise_utc=moonrise,
            moonset_utc=moonset,
            warnings=warnings,
        )

    def _calculate_with_astronomy_engine(
        self,
        birth_input: AstroBirthInput,
        local_dt: datetime,
        utc_dt: datetime,
        jd: float,
        birth_time_known: bool,
        warnings: list[str],
    ) -> AstronomyChartResult:
        t = _datetime_to_astro_time(utc_dt)
        t_prev = _datetime_to_astro_time(utc_dt - timedelta(hours=1))
        t_next = _datetime_to_astro_time(utc_dt + timedelta(hours=1))
        dt_days = 2.0 / 24.0

        mean_ayanamsa = _compute_ayanamsa_deg(jd, birth_input.ayanamsa)
        # True ecliptic of date and apparent sidereal time include nutation.
        ayanamsa_val = mean_ayanamsa
        if birth_input.ayanamsa != AyanamsaMode.TROPICAL:
            ayanamsa_val += t._etilt().dpsi / 3600.0

        houses: list[HouseCuspData] = []
        asc_lon: float | None = None
        mc_lon: float | None = None
        asc_rashi_idx: int | None = None
        asc_rashi: str | None = None
        asc_vedic_rashi: str | None = None
        asc_nak: str | None = None
        asc_pada: int | None = None

        if birth_time_known:
            trop_asc, trop_mc, ramc_deg, eps_deg = _compute_asc_mc_tropical(
                t, birth_input.latitude, birth_input.longitude
            )
            asc_lon = normalize_deg(trop_asc - ayanamsa_val)
            mc_lon = normalize_deg(trop_mc - ayanamsa_val)
            (
                asc_rashi_idx,
                asc_rashi,
                asc_vedic_rashi,
                _,
                _,
                _,
                asc_nak,
                _,
                asc_pada,
            ) = _sign_and_nakshatra(asc_lon)

            if birth_input.house_system == HouseSystem.WHOLE_SIGN and asc_rashi_idx is not None:
                sidereal_cusps = [normalize_deg((asc_rashi_idx + i) * 30.0) for i in range(12)]
            elif birth_input.house_system == HouseSystem.EQUAL:
                sidereal_cusps = [normalize_deg(asc_lon + i * 30.0) for i in range(12)]
            else:
                if birth_input.house_system == HouseSystem.PLACIDUS and abs(birth_input.latitude) >= 90 - eps_deg:
                    warnings.append("Placidus is unavailable at polar latitude; returned Porphyry cusps.")
                trop_cusps = _compute_tropical_cusps(
                    trop_asc,
                    trop_mc,
                    ramc_deg,
                    eps_deg,
                    birth_input.latitude,
                    birth_input.house_system,
                )
                sidereal_cusps = [normalize_deg(c - ayanamsa_val) for c in trop_cusps]

            for idx, cusp_lon in enumerate(sidereal_cusps, start=1):
                r_idx, r_name, _, r_lord, deg_r, *_ = _sign_and_nakshatra(cusp_lon)
                houses.append(
                    HouseCuspData(
                        house_number=idx,
                        cusp_longitude=cusp_lon,
                        rashi_index=r_idx,
                        rashi_name=r_name,
                        rashi_lord=r_lord,
                        degree_in_rashi=deg_r,
                    )
                )

        planet_keys = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"]
        if birth_input.include_outer_planets:
            planet_keys.extend(["Uranus", "Neptune", "Pluto"])

        planets: dict[str, PlanetPositionData] = {}
        for p_name in planet_keys:
            trop_lon, lat, dist = _tropical_body_ecliptic(p_name, t)
            lon_prev, _, _ = _tropical_body_ecliptic(p_name, t_prev)
            lon_next, _, _ = _tropical_body_ecliptic(p_name, t_next)
            speed = angular_diff(lon_next, lon_prev) / dt_days
            lon = normalize_deg(trop_lon - ayanamsa_val)

            r_idx, r_name, v_name, r_lord, deg_r, n_idx, n_name, n_lord, pada = (
                _sign_and_nakshatra(lon)
            )
            house_num = _find_house_for_longitude(
                lon, houses, birth_input.house_system, asc_rashi_idx
            )
            planets[p_name] = PlanetPositionData(
                planet=p_name,
                longitude=lon,
                latitude=round(lat, 6),
                distance_au=round(dist, 6),
                speed_longitude=round(speed, 6),
                is_retrograde=speed < 0.0,
                rashi_index=r_idx,
                rashi_name=r_name,
                vedic_rashi_name=v_name,
                rashi_lord=r_lord,
                degree_in_rashi=deg_r,
                nakshatra_index=n_idx,
                nakshatra_name=n_name,
                nakshatra_lord=n_lord,
                pada=pada,
                house=house_num,
            )

        node_fn = (
            _true_lunar_node_tropical_deg
            if birth_input.node_type == NodeType.TRUE
            else _mean_lunar_node_tropical_deg
        )
        rahu_trop = node_fn(jd)
        rahu_prev = node_fn(jd - 1.0 / 24.0)
        rahu_next = node_fn(jd + 1.0 / 24.0)
        rahu_speed = angular_diff(rahu_next, rahu_prev) / dt_days
        rahu_lon = normalize_deg(rahu_trop - mean_ayanamsa)
        ketu_lon = normalize_deg(rahu_lon + 180.0)

        for n_label, n_lon in (("Rahu", rahu_lon), ("Ketu", ketu_lon)):
            r_idx, r_name, v_name, r_lord, deg_r, n_idx, n_name, n_lord, pada = (
                _sign_and_nakshatra(n_lon)
            )
            house_num = _find_house_for_longitude(
                n_lon, houses, birth_input.house_system, asc_rashi_idx
            )
            planets[n_label] = PlanetPositionData(
                planet=n_label,
                longitude=n_lon,
                latitude=0.0,
                distance_au=0.0,
                speed_longitude=round(rahu_speed, 6),
                is_retrograde=rahu_speed < 0.0,
                rashi_index=r_idx,
                rashi_name=r_name,
                vedic_rashi_name=v_name,
                rashi_lord=r_lord,
                degree_in_rashi=deg_r,
                nakshatra_index=n_idx,
                nakshatra_name=n_name,
                nakshatra_lord=n_lord,
                pada=pada,
                house=house_num,
            )

        sunrise, sunset, moonrise, moonset = self._compute_rise_set_astro(
            local_dt.date(),
            birth_input.iana_timezone,
            birth_input.latitude,
            birth_input.longitude,
        )

        return AstronomyChartResult(
            engine_name=self.engine_name,
            engine_version=self.engine_version,
            calculation_settings={
                "calculation_revision": CALCULATION_REVISION,
                "latitude": birth_input.latitude,
                "longitude": birth_input.longitude,
                "ayanamsa": birth_input.ayanamsa.value,
                "house_system": birth_input.house_system.value,
                "node_type": birth_input.node_type.value,
                "birth_time_accuracy": birth_input.birth_time_accuracy.value,
                "dasha_year_days": birth_input.dasha_year_days,
                "ephemerides": {"classical_planets": "astronomy-engine", "lunar_node": "local analytical formula"},
                "ecliptic_conversion": "single_eqj_to_ect",
            },
            julian_day=jd,
            utc_datetime=utc_dt,
            local_datetime=local_dt,
            iana_timezone=birth_input.iana_timezone,
            ayanamsa_mode=birth_input.ayanamsa,
            ayanamsa_value=round(ayanamsa_val, 6),
            house_system=birth_input.house_system,
            birth_time_known=birth_time_known,
            ascendant_longitude=asc_lon,
            ascendant_rashi_index=asc_rashi_idx,
            ascendant_rashi=asc_rashi,
            ascendant_vedic_rashi=asc_vedic_rashi,
            ascendant_nakshatra=asc_nak,
            ascendant_pada=asc_pada,
            mc_longitude=mc_lon,
            planets=planets,
            houses=houses,
            sunrise_utc=sunrise,
            sunset_utc=sunset,
            moonrise_utc=moonrise,
            moonset_utc=moonset,
            warnings=warnings,
        )

    def calculate_at_utc(
        self,
        utc_dt: datetime,
        latitude: float,
        longitude: float,
        *,
        iana_timezone: str = "UTC",
        ayanamsa: AyanamsaMode = AyanamsaMode.LAHIRI,
        house_system: HouseSystem = HouseSystem.WHOLE_SIGN,
        node_type: NodeType = NodeType.MEAN,
        include_outer_planets: bool = False,
    ) -> AstronomyChartResult:
        """Compute chart directly for a known UTC instant (for transits, Prashna, Solar Return)."""
        tz = ZoneInfo(iana_timezone)
        if utc_dt.tzinfo is None:
            utc_dt = utc_dt.replace(tzinfo=UTC)
        local_dt = utc_dt.astimezone(tz)
        birth_input = AstroBirthInput(
            date_of_birth=local_dt.date(),
            birth_time=local_dt.time().replace(tzinfo=None),
            birth_time_accuracy="exact",
            latitude=latitude,
            longitude=longitude,
            iana_timezone=iana_timezone,
            ayanamsa=ayanamsa,
            house_system=house_system,
            node_type=node_type,
            include_outer_planets=include_outer_planets,
        )
        return self._calculate_at_instant(birth_input, local_dt, utc_dt.astimezone(UTC), True, [])

    def find_solar_return_utc(
        self,
        natal_sun_longitude: float,
        target_year: int,
        natal_month: int,
        natal_day: int,
        ayanamsa: AyanamsaMode = AyanamsaMode.LAHIRI,
    ) -> datetime:
        """Find exact UTC timestamp when Sun returns to `natal_sun_longitude` in `target_year`."""
        approx_day = min(natal_day, 28) if natal_month == 2 else natal_day
        guess = datetime(target_year, natal_month, approx_day, 12, 0, 0, tzinfo=UTC)

        def _sun_lon(dt: datetime) -> float:
            jd = _julian_day_utc(dt)
            aya = _compute_ayanamsa_deg(jd, ayanamsa)
            if ayanamsa != AyanamsaMode.TROPICAL:
                aya += _datetime_to_astro_time(dt)._etilt().dpsi / 3600.0
            if self.use_swisseph:
                with _SWE_LOCK:
                    jd_swe = swe.julday(
                        dt.year,
                        dt.month,
                        dt.day,
                        dt.hour + dt.minute / 60.0 + (dt.second + dt.microsecond / 1_000_000) / 3600.0,
                    )
                    flags = swe.FLG_SWIEPH
                    if ayanamsa != AyanamsaMode.TROPICAL:
                        swe.set_sid_mode(_SWE_SIDM[ayanamsa])
                        flags |= swe.FLG_SIDEREAL
                    xx = swe.calc_ut(jd_swe, swe.SUN, flags)[0]
                    return normalize_deg(float(xx[0]))
            trop, _, _ = _tropical_body_ecliptic("Sun", _datetime_to_astro_time(dt))
            return normalize_deg(trop - aya)

        cur = guess
        for _ in range(15):
            cur_lon = _sun_lon(cur)
            diff = angular_diff(natal_sun_longitude, cur_lon)
            if abs(diff) < 1e-6:
                break
            # Sun moves ~0.9856 deg/day
            cur = cur + timedelta(days=diff / 0.985647)
        return cur


astronomy_engine = AstronomyEngine()
