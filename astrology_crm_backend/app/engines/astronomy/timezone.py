"""Historical timezone resolution using Python zoneinfo and IANA tzdata."""

from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.enums import BirthTimeAccuracy
from app.core.exceptions import ValidationError


def resolve_birth_datetime(
    dob: date,
    birth_time: time | None,
    iana_timezone: str,
    birth_time_accuracy: BirthTimeAccuracy = BirthTimeAccuracy.EXACT,
) -> tuple[datetime, datetime, bool, list[str]]:
    """Resolve local birth date/time to timezone-aware local and UTC datetimes."""
    try:
        tz = ZoneInfo(iana_timezone)
    except ZoneInfoNotFoundError as exc:
        raise ValidationError(
            detail=f"Invalid IANA timezone: {iana_timezone}",
            error_code="INVALID_TIMEZONE",
        ) from exc

    warnings: list[str] = []
    birth_time_known = (
        birth_time is not None and birth_time_accuracy != BirthTimeAccuracy.UNKNOWN
    )

    if birth_time is None:
        effective_time = time(12, 0, 0)
        warnings.append(
            "Birth time is missing; using 12:00 local civil noon proxy for slow planetary positions. "
            "Ascendant, house cusps, and time-sensitive calculations are omitted."
        )
    elif birth_time_accuracy == BirthTimeAccuracy.UNKNOWN:
        effective_time = birth_time
        warnings.append(
            "Birth time accuracy is marked UNKNOWN; Ascendant and house-dependent calculations are omitted."
        )
    else:
        effective_time = birth_time
        if birth_time_accuracy == BirthTimeAccuracy.ESTIMATED:
            warnings.append(
                "Birth time is marked ESTIMATED; Lagna/cusp boundaries near sign edges should be verified."
            )

    naive_dt = datetime.combine(dob, effective_time.replace(tzinfo=None))
    local_dt = naive_dt.replace(tzinfo=tz, fold=effective_time.fold)
    utc_dt = local_dt.astimezone(UTC)

    if birth_time_known:
        other = local_dt.replace(fold=1 - local_dt.fold)
        if utc_dt.astimezone(tz).replace(tzinfo=None) != naive_dt:
            warnings.append("Local birth time does not exist because of a timezone transition. Verify the recorded time.")
            birth_time_known = False
        elif local_dt.utcoffset() != other.utcoffset():
            warnings.append("Local birth time is ambiguous because of a timezone transition. Verify which UTC offset applied.")
            birth_time_known = False

    return local_dt, utc_dt, birth_time_known, warnings
