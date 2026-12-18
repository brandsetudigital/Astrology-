"""Location search, geocoding resolution, and historical timezone endpoints."""

from datetime import date, time
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.core.dependencies import require_any_staff
from app.core.enums import BirthTimeAccuracy
from app.integrations.geocoding.service import resolve_location, search_locations, suggest_locations
from app.integrations.timezone.service import convert_historical_birth_time
from app.modules.users.models import User

router = APIRouter(prefix="/locations", tags=["Locations & Timezone"])


class LocationResolveRequest(BaseModel):
    place: str = Field(min_length=2, max_length=255)


class TimezoneConvertRequest(BaseModel):
    date_of_birth: date
    birth_time: time | None = None
    birth_time_accuracy: BirthTimeAccuracy = BirthTimeAccuracy.EXACT
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    iana_timezone: str | None = None


@router.get("/search")
async def search_locations_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    q: Annotated[str, Query(min_length=2, max_length=200)],
    limit: Annotated[int, Query(ge=1, le=10)] = 5,
    autocomplete: bool = False,
) -> dict[str, Any]:
    """Search geographic locations returning coordinates and IANA timezones."""
    results = await (suggest_locations if autocomplete else search_locations)(q, limit=limit)
    return {"query": q, "count": len(results), "results": results}


@router.post("/resolve")
async def resolve_location_endpoint(
    payload: LocationResolveRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
) -> dict[str, Any]:
    """Resolve a birth place string into latitude, longitude, state, country, and IANA timezone."""
    return await resolve_location(payload.place)


@router.post("/timezone")
async def convert_timezone_endpoint(
    payload: TimezoneConvertRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
) -> dict[str, Any]:
    """Compute historical UTC offset, DST status, and UTC birth datetime using zoneinfo."""
    return convert_historical_birth_time(
        dob=payload.date_of_birth,
        birth_time=payload.birth_time,
        latitude=payload.latitude,
        longitude=payload.longitude,
        iana_timezone=payload.iana_timezone,
        birth_time_accuracy=payload.birth_time_accuracy,
    )
