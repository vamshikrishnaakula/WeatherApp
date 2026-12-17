import os
from typing import Any
from urllib.parse import quote

import httpx
from fastapi import APIRouter, HTTPException, Query, Request, Response

from .database import Database
from .errors import ValidationError
from .exports import FORMATS, export_records
from .schemas import CreateRecord, UpdateRecord
from .validation import parse_location_input, validate_date_range
from .weather import WeatherService

router = APIRouter(prefix="/api")


def _database(request: Request) -> Database:
    return request.app.state.database


def _weather(request: Request) -> WeatherService:
    return request.app.state.weather


def _check_id(record_id: int) -> None:
    if record_id < 1:
        raise ValidationError("id must be a positive integer", "id")


@router.get("/weather")
async def get_weather(request: Request, q: str = ""):
    location = parse_location_input(q)
    place = await _weather(request).geocode(location)
    forecast = await _weather(request).fetch_current(place)
    return {"place": place, **forecast}


@router.post("/records", status_code=201)
async def create_record(body: CreateRecord, request: Request):
    location = parse_location_input(body.location)
    validate_date_range(body.start_date, body.end_date)
    service = _weather(request)
    place = await service.geocode(location)
    daily = await service.fetch_daily(place, body.start_date, body.end_date)
    return _database(request).create(
        {
            "query": location["query"],
            "location_name": place["name"],
            "country": place.get("country"),
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "start_date": body.start_date,
            "end_date": body.end_date,
            "notes": body.notes,
            "daily": daily,
        }
    )


@router.get("/records")
async def list_records(request: Request):
    return _database(request).list()


@router.get("/records/{record_id}")
async def get_record(record_id: int, request: Request):
    _check_id(record_id)
    record = _database(request).get(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Record not found")
    return record


@router.put("/records/{record_id}")
async def update_record(record_id: int, body: UpdateRecord, request: Request):
    _check_id(record_id)
    database = _database(request)
    current = database.get(record_id)
    if current is None:
        raise HTTPException(status_code=404, detail="Record not found")

    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise ValidationError("Provide at least one field to update")
    if any(value is None for value in changes.values()):
        raise ValidationError("Update fields cannot be null")

    if "location" in changes and not isinstance(changes["location"], str):
        raise ValidationError("location must be a string", "location")
    if "notes" in changes and len(changes["notes"]) > 500:
        raise ValidationError("notes must be a string up to 500 chars", "notes")

    fields: dict[str, Any] = {}
    if "notes" in changes:
        fields["notes"] = changes["notes"]

    location_changed = (
        "location" in changes and changes["location"] != current["query"]
    )
    start = changes.get("start_date", current["start_date"])
    end = changes.get("end_date", current["end_date"])
    dates_changed = start != current["start_date"] or end != current["end_date"]

    # Stored temperatures are fetched data, not editable fields. Refresh them when
    # the location or date range changes.
    if location_changed or dates_changed:
        validate_date_range(start, end)
        if location_changed:
            parsed_location = parse_location_input(changes["location"])
            place = await _weather(request).geocode(parsed_location)
            query = parsed_location["query"]
        else:
            place = {
                "name": current["location_name"],
                "country": current.get("country"),
                "latitude": current["latitude"],
                "longitude": current["longitude"],
            }
            query = current["query"]

        fields.update(
            {
                "query": query,
                "location_name": place["name"],
                "country": place.get("country"),
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "start_date": start,
                "end_date": end,
                "daily": await _weather(request).fetch_daily(place, start, end),
            }
        )
    elif "location" in changes:
        # A normalized but equivalent location still needs validation and storage.
        parsed_location = parse_location_input(changes["location"])
        fields["query"] = parsed_location["query"]

    updated = database.update(record_id, fields)
    if updated is None:
        raise HTTPException(status_code=404, detail="Record not found")
    return updated


@router.delete("/records/{record_id}", status_code=204)
async def delete_record(record_id: int, request: Request):
    _check_id(record_id)
    if not _database(request).delete(record_id):
        raise HTTPException(status_code=404, detail="Record not found")
    return Response(status_code=204)


@router.get("/records/{record_id}/extras")
async def get_record_extras(record_id: int, request: Request):
    _check_id(record_id)
    record = _database(request).get(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Record not found")

    latitude = record["latitude"]
    longitude = record["longitude"]
    delta = 0.05
    videos = {
        "searchUrl": (
            "https://www.youtube.com/results?search_query="
            + quote(record["location_name"] + " travel guide")
        ),
        "items": [],
    }

    api_key = os.getenv("YOUTUBE_API_KEY")
    if api_key:
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                response = await client.get(
                    "https://www.googleapis.com/youtube/v3/search",
                    params={
                        "part": "snippet",
                        "type": "video",
                        "maxResults": 3,
                        "q": record["location_name"] + " travel guide",
                        "key": api_key,
                    },
                )
                response.raise_for_status()
                videos["items"] = [
                    {
                        "id": item["id"]["videoId"],
                        "title": item["snippet"]["title"],
                        "channel": item["snippet"]["channelTitle"],
                    }
                    for item in response.json().get("items", [])
                ]
        except (httpx.RequestError, httpx.HTTPStatusError, KeyError):
            # Keep the regular YouTube search link if the optional API call fails.
            pass

    return {
        "map": {
            "embedUrl": (
                "https://www.openstreetmap.org/export/embed.html"
                f"?bbox={longitude-delta},{latitude-delta},"
                f"{longitude+delta},{latitude+delta}&layer=mapnik"
                f"&marker={latitude},{longitude}"
            ),
            "googleMapsUrl": (
                "https://www.google.com/maps/search/?api=1"
                f"&query={latitude},{longitude}"
            ),
        },
        "videos": videos,
    }


@router.get("/export")
async def export_data(
    request: Request,
    format: str = "json",
    record_id: int | None = Query(default=None, alias="id"),
):
    format = format.lower()
    if format not in FORMATS:
        raise ValidationError(
            f"format must be one of: {', '.join(FORMATS)}",
            "format",
        )
    database = _database(request)
    if record_id is None:
        records = database.list()
    else:
        _check_id(record_id)
        record = database.get(record_id)
        records = [record] if record is not None else []

    return Response(
        content=export_records(records, format),
        media_type=FORMATS[format],
        headers={
            "Content-Disposition": f'attachment; filename="weather-export.{format}"'
        },
    )
