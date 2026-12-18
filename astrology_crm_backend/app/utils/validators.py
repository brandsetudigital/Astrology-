"""Reusable domain validation and string sanitization utilities."""

import math
import re
from datetime import date, datetime, time

_EMAIL_REGEX = re.compile(
    r"^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
    r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$"
)
_INDIAN_MOBILE_REGEX = re.compile(r"^[6-9]\d{9}$")
_E164_MOBILE_REGEX = re.compile(r"^\+[1-9]\d{6,14}$")
_CONTROL_CHARS_WITH_NEWLINES_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_CONTROL_CHARS_NO_NEWLINES_RE = re.compile(r"[\x00-\x1f\x7f]")
_MULTI_SPACE_RE = re.compile(r" {2,}")

_MIN_BIRTH_DATE = date(1900, 1, 1)


def validate_mobile_number(mobile: str) -> str:
    """Validate and normalize an Indian or international E.164 mobile number."""
    if not isinstance(mobile, str):
        raise ValueError("Mobile number must be a string")

    cleaned = re.sub(r"[\s\-().]+", "", mobile.strip())
    if not cleaned:
        raise ValueError("Mobile number cannot be empty")

    if cleaned.startswith("00"):
        cleaned = f"+{cleaned[2:]}"

    if cleaned.startswith("+"):
        if cleaned.startswith("+91"):
            national = cleaned[3:]
            if not _INDIAN_MOBILE_REGEX.fullmatch(national):
                raise ValueError(
                    "Invalid Indian mobile number; expected 10 digits starting with 6-9"
                )
            return f"+91{national}"
        if not _E164_MOBILE_REGEX.fullmatch(cleaned):
            raise ValueError(
                "Invalid international mobile number; expected E.164 format (+<country><number>)"
            )
        return cleaned

    if len(cleaned) == 11 and cleaned.startswith("0"):
        cleaned = cleaned[1:]
    elif len(cleaned) == 12 and cleaned.startswith("91"):
        cleaned = cleaned[2:]

    if _INDIAN_MOBILE_REGEX.fullmatch(cleaned):
        return f"+91{cleaned}"

    raise ValueError(
        "Invalid mobile number; provide a 10-digit Indian number or E.164 number with country code"
    )


def validate_email(email: str) -> str:
    """Validate and normalize an email address to lowercase."""
    if not isinstance(email, str):
        raise ValueError("Email must be a string")

    normalized = email.strip().lower()
    if not normalized or len(normalized) > 254:
        raise ValueError("Email address must be between 1 and 254 characters")
    if ".." in normalized.split("@")[0]:
        raise ValueError("Email address contains invalid consecutive dots")
    if not _EMAIL_REGEX.fullmatch(normalized):
        raise ValueError("Invalid email address format")

    return normalized


def validate_date_of_birth(dob: date | str) -> date:
    """Validate a date of birth (ISO string or date) ensuring a realistic past date."""
    if isinstance(dob, datetime):
        parsed_date = dob.date()
    elif isinstance(dob, date):
        parsed_date = dob
    elif isinstance(dob, str):
        stripped = dob.strip()
        if not stripped:
            raise ValueError("Date of birth cannot be empty")
        try:
            parsed_date = date.fromisoformat(stripped)
        except ValueError as exc:
            raise ValueError(
                "Invalid date of birth format; expected ISO format YYYY-MM-DD"
            ) from exc
    else:
        raise ValueError("Date of birth must be a date or ISO string (YYYY-MM-DD)")

    today = date.today()
    if parsed_date > today:
        raise ValueError("Date of birth cannot be in the future")
    if parsed_date < _MIN_BIRTH_DATE:
        raise ValueError(f"Date of birth cannot be earlier than {_MIN_BIRTH_DATE.isoformat()}")

    return parsed_date


def validate_birth_time(birth_time: time | str) -> time:
    """Validate and parse 24-hour (HH:MM[:SS]) or 12-hour AM/PM (HH:MM[:SS] AM/PM) birth time."""
    if isinstance(birth_time, time):
        return birth_time.replace(tzinfo=None)

    if isinstance(birth_time, str):
        stripped = birth_time.strip()
        if not stripped:
            raise ValueError("Birth time cannot be empty")

        normalized = re.sub(r"\s+", " ", stripped).upper()
        for fmt in ("%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p"):
            try:
                return datetime.strptime(normalized, fmt).time()
            except ValueError:
                continue

        raise ValueError(
            "Invalid birth time format; expected 24-hour HH:MM[:SS] or 12-hour HH:MM[:SS] AM/PM"
        )

    raise ValueError("Birth time must be a time object or HH:MM[:SS] string")


def format_birth_datetimes(
    dob: date | None,
    birth_time: time | None,
    iana_timezone: str | None,
) -> dict[str, str | None]:
    """Return local birth datetime ISO, UTC birth datetime ISO, and UTC offset label."""
    if dob is None or birth_time is None or not iana_timezone:
        return {
            "local_birth_datetime": None,
            "utc_birth_datetime": None,
            "utc_offset_label": None,
        }
    from datetime import UTC
    from zoneinfo import ZoneInfo

    tz = ZoneInfo(iana_timezone)
    local_dt = datetime.combine(dob, birth_time.replace(tzinfo=None)).replace(tzinfo=tz)
    utc_dt = local_dt.astimezone(UTC)
    offset = local_dt.utcoffset()
    offset_label = None
    if offset is not None:
        total_mins = int(offset.total_seconds() // 60)
        sign = "+" if total_mins >= 0 else "-"
        hh, mm = divmod(abs(total_mins), 60)
        offset_label = f"UTC{sign}{hh:02d}:{mm:02d}"
    return {
        "local_birth_datetime": local_dt.isoformat(),
        "utc_birth_datetime": utc_dt.isoformat(),
        "utc_offset_label": offset_label,
    }


def validate_coordinates(
    latitude: float,
    longitude: float,
) -> tuple[float, float]:
    """Validate geographic latitude (-90..90) and longitude (-180..180)."""
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError) as exc:
        raise ValueError("Latitude and longitude must be valid numbers") from exc

    if not math.isfinite(lat) or not math.isfinite(lon):
        raise ValueError("Latitude and longitude must be finite numbers")
    if not -90.0 <= lat <= 90.0:
        raise ValueError("Latitude must be between -90.0 and 90.0 degrees")
    if not -180.0 <= lon <= 180.0:
        raise ValueError("Longitude must be between -180.0 and 180.0 degrees")

    return lat, lon


def sanitize_string(
    value: str,
    max_length: int | None = None,
    allow_newlines: bool = True,
) -> str:
    """Strip unsafe control characters, normalize whitespace, and optionally check max_length."""
    if not isinstance(value, str):
        raise ValueError("Value must be a string")

    pattern = (
        _CONTROL_CHARS_WITH_NEWLINES_RE
        if allow_newlines
        else _CONTROL_CHARS_NO_NEWLINES_RE
    )
    cleaned = pattern.sub("", value).strip()

    if not allow_newlines:
        cleaned = _MULTI_SPACE_RE.sub(" ", cleaned)

    if max_length is not None:
        if max_length < 1:
            raise ValueError("max_length must be a positive integer")
        if len(cleaned) > max_length:
            raise ValueError(f"Value exceeds maximum allowed length of {max_length} characters")

    return cleaned
