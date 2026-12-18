"""Geocoding service supporting Google Maps Geocoding API, GeoNames, and built-in Gazetteer."""

import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import httpx
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.integrations.timezone.service import resolve_timezone_for_coordinates

# Curated offline gazetteer for deterministic fallback and disambiguation.
_CITY_GAZETTEER: list[dict[str, Any]] = [
    {"city": "Indore", "state": "Madhya Pradesh", "country": "India", "latitude": 22.7196, "longitude": 75.8577, "iana_timezone": "Asia/Kolkata"},
    # Ameli gram panchayat, Khategaon, Dewas. Coordinates from the BBNL public GP survey.
    # https://bbnl.nic.in/admnis/admin/showimg.aspx?ID=980#page=53
    {
        "city": "Ameli", "tehsil": "Khategaon", "district": "Dewas",
        "state": "Madhya Pradesh", "country": "India", "latitude": 22.706694,
        "longitude": 77.011444, "iana_timezone": "Asia/Kolkata",
    },
    {"city": "Mumbai", "state": "Maharashtra", "country": "India", "latitude": 19.0760, "longitude": 72.8777, "iana_timezone": "Asia/Kolkata"},
    {"city": "Delhi", "state": "Delhi", "country": "India", "latitude": 28.6139, "longitude": 77.2090, "iana_timezone": "Asia/Kolkata"},
    {"city": "New Delhi", "state": "Delhi", "country": "India", "latitude": 28.6139, "longitude": 77.2090, "iana_timezone": "Asia/Kolkata"},
    {"city": "Bengaluru", "state": "Karnataka", "country": "India", "latitude": 12.9716, "longitude": 77.5946, "iana_timezone": "Asia/Kolkata"},
    {"city": "Jaipur", "state": "Rajasthan", "country": "India", "latitude": 26.9124, "longitude": 75.7873, "iana_timezone": "Asia/Kolkata"},
    {"city": "Ujjain", "state": "Madhya Pradesh", "country": "India", "latitude": 23.1765, "longitude": 75.7885, "iana_timezone": "Asia/Kolkata"},
    {"city": "Varanasi", "state": "Uttar Pradesh", "country": "India", "latitude": 25.3176, "longitude": 82.9739, "iana_timezone": "Asia/Kolkata"},
    {"city": "Kolkata", "state": "West Bengal", "country": "India", "latitude": 22.5726, "longitude": 88.3639, "iana_timezone": "Asia/Kolkata"},
    {"city": "Chennai", "state": "Tamil Nadu", "country": "India", "latitude": 13.0827, "longitude": 80.2707, "iana_timezone": "Asia/Kolkata"},
    {"city": "Hyderabad", "state": "Telangana", "country": "India", "latitude": 17.3850, "longitude": 78.4867, "iana_timezone": "Asia/Kolkata"},
    {"city": "Pune", "state": "Maharashtra", "country": "India", "latitude": 18.5204, "longitude": 73.8567, "iana_timezone": "Asia/Kolkata"},
    {"city": "Ahmedabad", "state": "Gujarat", "country": "India", "latitude": 23.0225, "longitude": 72.5714, "iana_timezone": "Asia/Kolkata"},
    {"city": "Lucknow", "state": "Uttar Pradesh", "country": "India", "latitude": 26.8467, "longitude": 80.9462, "iana_timezone": "Asia/Kolkata"},
    {"city": "Bhopal", "state": "Madhya Pradesh", "country": "India", "latitude": 23.2599, "longitude": 77.4126, "iana_timezone": "Asia/Kolkata"},
    {"city": "Patna", "state": "Bihar", "country": "India", "latitude": 25.5941, "longitude": 85.1376, "iana_timezone": "Asia/Kolkata"},
    {"city": "Surat", "state": "Gujarat", "country": "India", "latitude": 21.1702, "longitude": 72.8311, "iana_timezone": "Asia/Kolkata"},
    {"city": "London", "state": "England", "country": "United Kingdom", "latitude": 51.5074, "longitude": -0.1278, "iana_timezone": "Europe/London"},
    {"city": "New York", "state": "New York", "country": "United States", "latitude": 40.7128, "longitude": -74.0060, "iana_timezone": "America/New_York"},
    {"city": "San Francisco", "state": "California", "country": "United States", "latitude": 37.7749, "longitude": -122.4194, "iana_timezone": "America/Los_Angeles"},
    {"city": "Toronto", "state": "Ontario", "country": "Canada", "latitude": 43.6532, "longitude": -79.3832, "iana_timezone": "America/Toronto"},
    {"city": "Dubai", "state": "Dubai", "country": "United Arab Emirates", "latitude": 25.2048, "longitude": 55.2708, "iana_timezone": "Asia/Dubai"},
    {"city": "Singapore", "state": "Singapore", "country": "Singapore", "latitude": 1.3521, "longitude": 103.8198, "iana_timezone": "Asia/Singapore"},
    {"city": "Sydney", "state": "New South Wales", "country": "Australia", "latitude": -33.8688, "longitude": 151.2093, "iana_timezone": "Australia/Sydney"},
    {"city": "Tokyo", "state": "Tokyo", "country": "Japan", "latitude": 35.6762, "longitude": 139.6503, "iana_timezone": "Asia/Tokyo"},
    {"city": "Paris", "state": "Ile-de-France", "country": "France", "latitude": 48.8566, "longitude": 2.3522, "iana_timezone": "Europe/Paris"},
    {"city": "Springfield", "state": "Illinois", "country": "United States", "latitude": 39.7817, "longitude": -89.6501, "iana_timezone": "America/Chicago"},
    {"city": "Springfield", "state": "Missouri", "country": "United States", "latitude": 37.2090, "longitude": -93.2923, "iana_timezone": "America/Chicago"},
]

_ADDRESS_LABELS = {"gram", "village", "teh", "tehsil", "tahsil", "dist", "district"}
_INDIA_INDEX = Path(__file__).with_name("india-places.sqlite3")


def _search_local_gazetteer(query: str, limit: int = 5) -> list[dict[str, Any]]:
    tokens = set(re.split(r"[\s,.]+", query.casefold().strip())) - _ADDRESS_LABELS - {""}
    if not tokens:
        return []
    matches: list[dict[str, Any]] = []
    for entry in _CITY_GAZETTEER:
        address = ", ".join(
            entry[field] for field in ("city", "tehsil", "district", "state", "country") if entry.get(field)
        )
        if all(token in address.casefold() for token in tokens):
            matches.append(
                {
                    **entry,
                    "display_name": address,
                    "provider": "local_gazetteer",
                }
            )
    return matches[:limit]


async def search_locations(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Search matching places using configured geocoding provider with local gazetteer fallback."""
    provider = (settings.GEOCODING_PROVIDER or "local_gazetteer").lower()
    timeout = httpx.Timeout(float(settings.API_TIMEOUT_SECONDS))

    if provider == "google" and settings.GOOGLE_MAPS_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.get(
                    "https://maps.googleapis.com/maps/api/geocode/json",
                    params={"address": query, "key": settings.GOOGLE_MAPS_API_KEY},
                )
            if resp.status_code == 200:
                data = resp.json()
                results: list[dict[str, Any]] = []
                for item in data.get("results", [])[:limit]:
                    loc = item.get("geometry", {}).get("location", {})
                    lat = loc.get("lat")
                    lng = loc.get("lng")
                    if lat is None or lng is None:
                        continue
                    comps = {
                        c["types"][0]: c["long_name"]
                        for c in item.get("address_components", [])
                        if c.get("types")
                    }
                    results.append(
                        {
                            "display_name": item.get("formatted_address", query),
                            "city": comps.get("locality") or comps.get("administrative_area_level_2"),
                            "state": comps.get("administrative_area_level_1"),
                            "country": comps.get("country"),
                            "latitude": float(lat),
                            "longitude": float(lng),
                            "iana_timezone": resolve_timezone_for_coordinates(float(lat), float(lng)),
                            "provider": "google_geocoding",
                        }
                    )
                if results:
                    return results
        except httpx.HTTPError:
            pass

    if provider == "geonames" and settings.GEONAMES_USERNAME:
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.get(
                    "https://secure.geonames.org/searchJSON",
                    params={"q": query, "maxRows": limit, "username": settings.GEONAMES_USERNAME},
                )
            if resp.status_code == 200:
                data = resp.json()
                results = []
                for item in data.get("geonames", [])[:limit]:
                    lat = float(item["lat"])
                    lng = float(item["lng"])
                    results.append(
                        {
                            "display_name": f"{item.get('name')}, {item.get('adminName1', '')}, {item.get('countryName', '')}".strip(", "),
                            "city": item.get("name"),
                            "state": item.get("adminName1"),
                            "country": item.get("countryName"),
                            "latitude": lat,
                            "longitude": lng,
                            "iana_timezone": resolve_timezone_for_coordinates(lat, lng),
                            "provider": "geonames",
                        }
                    )
                if results:
                    return results
        except httpx.HTTPError:
            pass

    return _search_local_gazetteer(query, limit=limit)


def _suggest_india_places(query: str, limit: int) -> list[dict[str, Any]]:
    results = _search_local_gazetteer(query, limit)
    if len(results) >= limit or not _INDIA_INDEX.is_file():
        return results

    pieces = re.sub(r"[,.]+", " ", query.casefold()).split()
    words = [word for word in pieces if word not in _ADDRESS_LABELS and word != "india"]
    if not words:
        return results
    # Include full multi-word names first, then filter district/state words independently.
    prefixes = [(" ".join(words), [])]
    if len(words) > 1:
        prefixes.append((words[0], words[1:]))
    with closing(sqlite3.connect(_INDIA_INDEX.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for prefix, qualifiers in prefixes:
            column = "hindi" if re.search(r"[\u0900-\u097f]", prefix) else "name"
            if len(prefix) < 2:
                continue
            conditions = " AND instr(lower(name || ' ' || hindi || ' ' || tehsil || ' ' || district || ' ' || state), ?) > 0" * len(qualifiers)
            matches = db.execute(
                f"SELECT * FROM place WHERE {column} >= ? AND {column} < ?{conditions} "
                f"ORDER BY {column} = ? DESC, population DESC, name, district, latitude LIMIT ?",
                (prefix, prefix + "\U0010ffff", *qualifiers, prefix, limit * 3),
            )
            for entry in matches:
                # Preserve manually sourced places over the general index at the same location.
                if any(
                    row["city"].casefold() == entry["name"].casefold()
                    and abs(row["latitude"] - entry["latitude"]) < 0.01
                    and abs(row["longitude"] - entry["longitude"]) < 0.01
                    for row in results
                ):
                    continue
                label = entry["hindi"] if column == "hindi" else entry["name"]
                parts = (label, entry["tehsil"], entry["district"], entry["state"], "India")
                address = ", ".join(dict.fromkeys(part for part in parts if part))
                results.append({
                    "city": entry["name"], "district": entry["district"], "state": entry["state"], "country": "India",
                    "display_name": address, "latitude": entry["latitude"], "longitude": entry["longitude"],
                    "iana_timezone": "Asia/Kolkata", "provider": "geonames_offline",
                })
                if len(results) == limit:
                    return results
    return results


async def suggest_locations(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Typeahead uses the offline India index before trying a configured provider."""
    matches = await run_in_threadpool(_suggest_india_places, query, limit)
    return matches or await search_locations(query, limit)


async def resolve_location(place_name: str) -> dict[str, Any]:
    """Resolve a place name to coordinates, administrative fields, IANA timezone, and ambiguity flag."""
    candidates = await search_locations(place_name, limit=5)
    if not candidates:
        return {
            "resolved": False,
            "ambiguous": False,
            "query": place_name,
            "candidates": [],
            "message": "Location could not be resolved from configured geocoder or local gazetteer.",
        }

    primary = candidates[0]
    return {
        "resolved": True,
        "ambiguous": len(candidates) > 1,
        "query": place_name,
        "city": primary.get("city"),
        "state": primary.get("state"),
        "country": primary.get("country"),
        "latitude": primary["latitude"],
        "longitude": primary["longitude"],
        "iana_timezone": primary["iana_timezone"],
        "provider": primary["provider"],
        "candidates": candidates,
    }
