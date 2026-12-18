# Third-Party Astrology Provider Capability Matrix

This matrix documents verified capabilities, authentication methods, and integration boundaries across the four supported providers (`AstrologyAPI`, `Prokerala`, `Free Astrology API`, and `Swiss Ephemeris / Local Astronomy Engine`), plus the 19-module capability registry.

## 1. Provider Authentication & Conventions

| Provider | Auth Mechanism | Base URL | Rate Limit / Caching | Notes |
|---|---|---|---|---|
| **AstrologyAPI** (`astrologyapi`) | HTTP Basic Auth (`ASTROLOGY_API_USER_ID:ASTROLOGY_API_KEY`) | `https://json.astrologyapi.com/v1` | 120 RPM, DB response cache | Commercial paid credits per call; multi-language via `Accept-Language` |
| **Prokerala** (`prokerala`) | OAuth2 Client Credentials (`POST /token`, Bearer token cached) | `https://api.prokerala.com` | 90 RPM, OAuth token cache + DB response cache | v2 endpoints (`/v2/astrology/...`) |
| **Free Astrology API** (`free_astrology`) | Header `x-api-key` | `https://json.freeastrologyapi.com` | 50 RPM, DB response cache | Verify commercial licensing terms before production use |
| **Swiss Ephemeris / Local** (`swiss_ephemeris` / `local_astronomy`) | Deterministic local library (`pyswisseph` if enabled & installed, else `astronomy-engine`) | `local://` | Unlimited local | Verify Swiss Ephemeris AGPL/Commercial license before enabling `SWISS_EPHEMERIS_ENABLED=true` |

## 2. Feature Capability Matrix

| Capability (`AstrologyFeature`) | AstrologyAPI | Prokerala | Free Astrology API | Swiss Ephemeris / Local |
|---|---|---|---|---|
| `get_birth_details` | Supported (`/birth_details`) | Supported (`/v2/astrology/birth-details`) | Supported (`/planets/extended`) | Supported |
| `get_planet_positions` | Supported (`/planets/extended`) | Supported (`/v2/astrology/planet-position`) | Supported (`/planets/extended`) | Supported |
| `get_birth_chart` | Supported (`/horo_chart/D1` + `/horo_chart_image/D1`) | Supported (`/v2/astrology/birth-chart`) | Supported (`/horoscope-chart-svg-code`) | Supported (North/South SVG + JSON) |
| `get_divisional_chart` | Supported (`/horo_chart/{varga}`) | Supported (`/v2/astrology/divisional-planet-position`) | Supported (`/navamsa-chart-info`) | Supported (D1-D60) |
| `get_nakshatra` | Supported (`/astro_details`) | Supported (`/v2/astrology/birth-details`) | Supported (`/planets/extended`) | Supported |
| `get_panchang` | Supported (`/basic_panchang`) | Supported (`/v2/astrology/panchang`) | Supported (`/panchang`) | Supported |
| `get_dasha` | Supported (`/current_vdasha_all`) | Supported (`/v2/astrology/dasha-periods`) | Supported (`/vimsottari/maha-dashas`) | Supported (Vimshottari) |
| `get_transits` | Unsupported | Unsupported | Unsupported | Supported (Gochar & Solar Return) |
| `get_yogas` | Supported (`/astro_details`) | Supported (`/v2/astrology/yoga-details`) | Unsupported | Supported |
| `get_doshas` | Supported (`/manglik`, `/kalsarpa_details`, `/pitra_dosha_report`) | Supported (`/v2/astrology/mangal-dosha`, `/kaalsarp-dosha`, `/sade-sati`) | Unsupported | Supported |
| `get_kp_analysis` | Supported (`/kp_planets`, `/kp_house_cusps`) | Unsupported | Unsupported | Supported (KP Placidus Sub-Lords) |
| `get_lal_kitab_analysis` | Supported (`/lalkitab_horoscope`, `/lalkitab_planets`) | Unsupported | Unsupported | Supported |
| `get_western_analysis` | Supported (`/western_horoscope`) | Unsupported | Unsupported | Supported (Tropical) |
| `get_numerology` | Supported (`/numero_table`) | Unsupported | Unsupported | Supported (Deterministic Chaldean/Pythagorean/Lo Shu) |
| `get_compatibility` | Supported (`/match_ashtakoot_points`) | Supported (`/v2/astrology/kundli-matching`) | Supported (`/match-making/ashtakoot-score`) | Supported (36-pt Ashtakoot) |
| `get_muhurat` | Unsupported | Supported (`/v2/astrology/auspicious-period`) | Unsupported | Supported |
| `get_remedies` | Supported (`/gem_suggestion`, `/rudraksha_suggestion`, `/puja_suggestion`) — *filtered by internal Astrologer review* | Unsupported | Unsupported | Internal Verified Remedies Engine |
