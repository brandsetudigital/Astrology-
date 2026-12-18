"""Response normalizers converting heterogeneous provider payloads into canonical CRM schemas."""

from typing import Any


def normalize_planet_list(provider: str, raw_planets: Any) -> list[dict[str, Any]]:
    """Normalize planet arrays or maps from AstrologyAPI, Prokerala, FreeAstrologyAPI, or local engine."""
    normalized: list[dict[str, Any]] = []

    if isinstance(raw_planets, dict):
        # Local engine dict keyed by planet name OR wrapped list {"items": [...]} OR FreeAstrologyAPI nested dict
        if "items" in raw_planets and isinstance(raw_planets["items"], list):
            raw_planets = raw_planets["items"]
        elif "output" in raw_planets and isinstance(raw_planets["output"], (list, dict)):
            raw_planets = raw_planets["output"]
        elif "planets" in raw_planets and isinstance(raw_planets["planets"], (list, dict)):
            raw_planets = raw_planets["planets"]

    if isinstance(raw_planets, dict):
        items = list(raw_planets.values())
    elif isinstance(raw_planets, list):
        items = raw_planets
    else:
        return normalized

    for item in items:
        if not isinstance(item, dict):
            continue
        name = item.get("planet") or item.get("name") or item.get("planet_name") or item.get("localized_name") or "Unknown"
        if isinstance(name, str) and name.isupper():
            name = name.title()
        lon = item.get("longitude") or item.get("fullDegree") or item.get("full_degree") or item.get("degree")
        deg_in_sign = item.get("degree_in_rashi") or item.get("normDegree") or item.get("norm_degree") or item.get("current_sign_degree")
        rashi = item.get("rashi_name") or item.get("sign") or item.get("zodiac_sign")
        if isinstance(rashi, dict):
            rashi = rashi.get("name")
        nakshatra = item.get("nakshatra_name") or item.get("nakshatra")
        if isinstance(nakshatra, dict):
            nakshatra = nakshatra.get("name")
        retro = item.get("is_retrograde")
        if retro is None:
            is_ret = item.get("isRetro") or item.get("is_retro")
            retro = str(is_ret).lower() == "true" if is_ret is not None else False

        normalized.append(
            {
                "provider": provider,
                "planet": str(name),
                "longitude": float(lon) if lon is not None else None,
                "degree_in_rashi": float(deg_in_sign) if deg_in_sign is not None else None,
                "rashi_name": str(rashi) if rashi is not None else None,
                "nakshatra_name": str(nakshatra) if nakshatra is not None else None,
                "nakshatra_pada": item.get("pada") or item.get("nakshatra_pad"),
                "house": item.get("house") or item.get("house_number"),
                "speed_longitude": item.get("speed_longitude") or item.get("speed"),
                "is_retrograde": bool(retro),
            }
        )
    return normalized


def normalize_provider_response(
    *,
    provider: str,
    feature: str,
    raw_payload: dict[str, Any],
    calculation_settings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Wrap provider response in canonical envelope with explicit provenance and settings."""
    return {
        "provider": provider,
        "feature": feature,
        "calculation_settings": calculation_settings or {},
        "normalized": raw_payload,
    }
