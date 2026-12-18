"""Historical timezone conversion service using timezonefinder and Python zoneinfo."""

from datetime import UTC, date, time
from functools import lru_cache
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.enums import BirthTimeAccuracy
from app.core.exceptions import ValidationError
from app.engines.astronomy.timezone import resolve_birth_datetime

try:
    from timezonefinder import TimezoneFinder  # type: ignore[import-not-found]
except ImportError:
    TimezoneFinder = None


@lru_cache(maxsize=1)
def _get_tf() -> Any:
    return TimezoneFinder() if TimezoneFinder is not None else None


def resolve_timezone_for_coordinates(latitude: float, longitude: float) -> str:
    """Resolve IANA timezone identifier from coordinates using timezonefinder."""
    tf = _get_tf()
    if tf is not None:
        tz_name = tf.timezone_at(lat=latitude, lng=longitude)
        if tz_name:
            return str(tz_name)
    # Approximate nautical/India fallback only if timezonefinder is absent or ocean point
    if 6.0 <= latitude <= 37.5 and 68.0 <= longitude <= 97.5:
        return "Asia/Kolkata"
    return "UTC"


def convert_historical_birth_time(
    *,
    dob: date,
    birth_time: time | None,
    latitude: float,
    longitude: float,
    iana_timezone: str | None = None,
    birth_time_accuracy: BirthTimeAccuracy = BirthTimeAccuracy.EXACT,
) -> dict[str, Any]:
    """Convert birth date/time to historical UTC datetime & offset without assuming +05:30."""
    resolved_tz = iana_timezone or resolve_timezone_for_coordinates(latitude, longitude)
    try:
        ZoneInfo(resolved_tz)
    except ZoneInfoNotFoundError as exc:
        raise ValidationError(
            detail=f"Invalid IANA timezone: {resolved_tz}",
            error_code="INVALID_TIMEZONE",
        ) from exc

    local_dt, utc_dt, birth_time_known, warnings = resolve_birth_datetime(
        dob=dob,
        birth_time=birth_time,
        iana_timezone=resolved_tz,
        birth_time_accuracy=birth_time_accuracy,
    )
    offset = local_dt.utcoffset()
    offset_seconds = int(offset.total_seconds()) if offset is not None else 0
    sign = "+" if offset_seconds >= 0 else "-"
    abs_sec = abs(offset_seconds)
    hours, rem = divmod(abs_sec, 3600)
    minutes = rem // 60
    offset_str = f"{sign}{hours:02d}:{minutes:02d}"

    return {
        "iana_timezone": resolved_tz,
        "historical_utc_offset": offset_str,
        "historical_utc_offset_hours": round(offset_seconds / 3600.0, 4),
        "is_dst": bool(local_dt.dst() and local_dt.dst().total_seconds() != 0),
        "local_birth_datetime": local_dt.isoformat(),
        "utc_birth_datetime": utc_dt.astimezone(UTC).isoformat(),
        "birth_time_known": birth_time_known,
        "warnings": warnings,
    }
