import re
from datetime import date, datetime, timedelta, timezone
from typing import Any

from .errors import ValidationError

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MAX_RANGE_DAYS = 5
_FORECAST_DAYS_AHEAD = 4


def parse_location_input(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, str) or not raw.strip():
        raise ValidationError("location is required", "location")

    query = re.sub(r"\s+", " ", raw.strip())
    if len(query) > 120:
        raise ValidationError("location is too long (max 120 chars)", "location")

    # Check coordinates first so they don't get mistaken for a place name.
    coordinates = re.fullmatch(
        r"(-?\d{1,3}(?:\.\d+)?)\s*[, ]\s*(-?\d{1,3}(?:\.\d+)?)",
        query,
    )
    if coordinates:
        latitude, longitude = map(float, coordinates.groups())
        if not -90 <= latitude <= 90:
            raise ValidationError("latitude must be between -90 and 90", "location")
        if not -180 <= longitude <= 180:
            raise ValidationError("longitude must be between -180 and 180", "location")
        return {
            "type": "coords",
            "lat": latitude,
            "lon": longitude,
            "query": query,
        }

    postal_patterns = (
        (r"\d{5}(?:-\d{4})?", "US"),
        (r"[A-Za-z]\d[A-Za-z] ?\d[A-Za-z]\d", "CA"),
        (r"[A-Za-z]{1,2}\d[A-Za-z\d]? ?\d[A-Za-z]{2}", "GB"),
    )
    for pattern, country in postal_patterns:
        if re.fullmatch(pattern, query):
            return {"type": "postal", "query": query, "country": country}

    if not re.search(r"[^\W_]", query, re.UNICODE):
        raise ValidationError("location contains no usable characters", "location")
    return {"type": "text", "query": query}


def parse_iso_date(value: Any, field: str = "date") -> date:
    if not isinstance(value, str) or not _ISO_DATE.fullmatch(value):
        raise ValidationError(f"{field} must be in YYYY-MM-DD format", field)
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError(f"{field} is not a real calendar date", field) from exc


def validate_date_range(
    start: Any,
    end: Any,
    today: date | None = None,
) -> dict[str, Any]:
    start_date = parse_iso_date(start, "start_date")
    end_date = parse_iso_date(end, "end_date")
    today = today or datetime.now(timezone.utc).date()

    if start_date > end_date:
        raise ValidationError("start_date must be on or before end_date", "start_date")
    if start_date < today:
        raise ValidationError(
            "Past dates aren't available on the free weather plan.",
            "start_date",
        )

    days = (end_date - start_date).days + 1
    if days > _MAX_RANGE_DAYS:
        raise ValidationError(
            f"Date range is limited to {_MAX_RANGE_DAYS} days (got {days}).",
            "end_date",
        )
    if end_date > today + timedelta(days=_FORECAST_DAYS_AHEAD):
        raise ValidationError(
            "Dates must fall within the free five-day forecast.",
            "end_date",
        )
    return {"start": start, "end": end, "days": days}
