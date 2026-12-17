import asyncio
from datetime import date, datetime, time, timedelta, timezone
from xml.etree import ElementTree

from fastapi.testclient import TestClient

from server.app.errors import ValidationError
from server.app.exports import export_records
from server.app.validation import parse_location_input, validate_date_range
from server.main import create_app
from server.app.weather import WeatherService


class FakeWeather:
    async def geocode(self, parsed):
        if parsed["query"] == "Nowhereville":
            raise ValidationError("not found", "location", 404)
        return {
            "name": "New York, NY" if parsed["query"] == "NYC" else parsed["query"],
            "country": "US",
            "latitude": 40.7,
            "longitude": -74,
        }

    async def fetch_daily(self, place, start, end):
        return [
            {"date": start, "temp_max": 10, "temp_min": 2, "precip": 0, "code": 1},
            {"date": end, "temp_max": 12, "temp_min": 3, "precip": 1.2, "code": 3},
        ]

    async def fetch_current(self, place):
        return {
            "current": {"temperature_2m": 10},
            "daily": {
                "time": ["2025-05-01"],
                "temperature_2m_max": [12],
                "temperature_2m_min": [3],
                "weather_code": [1],
            },
            "timezone": "America/New_York",
        }


class FixtureOpenWeather(WeatherService):
    def __init__(self, forecast):
        super().__init__(api_key="test-key")
        self.forecast = forecast

    async def _get_json(self, url, params, *, use_api_key=True):
        if url.endswith("/data/2.5/weather"):
            now = int(datetime.now(timezone.utc).timestamp())
            return {
                "main": {
                    "temp": 20,
                    "feels_like": 18,
                    "humidity": 50,
                },
                "wind": {"speed": 5},
                "weather": [{"id": 501, "icon": "10d"}],
                "sys": {"sunrise": now - 60, "sunset": now + 60},
                "dt": now,
                "timezone": 0,
            }
        return self.forecast


def _forecast_for_next_five_days():
    today = datetime.now(timezone.utc).date()
    entries = []
    for day_offset in range(5):
        forecast_date = today + timedelta(days=day_offset)
        for hour, temperature, condition, rain in (
            (8, 10, 801, 0.2),
            (15, 16, 501, 1.0),
        ):
            timestamp = int(
                datetime.combine(
                    forecast_date,
                    time(hour),
                    tzinfo=timezone.utc,
                ).timestamp()
            )
            entries.append(
                {
                    "dt": timestamp,
                    "main": {
                        "temp": temperature,
                        "temp_min": temperature - 2,
                        "temp_max": temperature + 2,
                    },
                    "weather": [{"id": condition}],
                    "rain": {"3h": rain},
                    "pop": 0.5,
                }
            )
    return {"city": {"timezone": 0}, "list": entries}


def test_location_parsing_and_validation():
    assert parse_location_input("40.7128, -74.0060")["type"] == "coords"
    assert parse_location_input("11776")["type"] == "postal"
    assert parse_location_input("11776")["country"] == "US"
    assert parse_location_input("M5V 3L9")["type"] == "postal"
    assert parse_location_input("M5V 3L9")["country"] == "CA"
    assert parse_location_input("Eiffel Tower")["type"] == "text"

    for location, message in (("95, 10", "latitude"), ("   ", "required")):
        try:
            parse_location_input(location)
        except ValidationError as exc:
            assert message in exc.message
        else:
            raise AssertionError(f"Expected validation error for {location!r}")


def test_date_validation():
    today = date(2026, 12, 16)
    tomorrow = today + timedelta(days=1)
    five_days_out = today + timedelta(days=5)
    cases = [
        ("2026-02-31", "2026-03-01", "real calendar"),
        (tomorrow.isoformat(), today.isoformat(), "on or before"),
        ((today - timedelta(days=1)).isoformat(), today.isoformat(), "Past dates"),
        (today.isoformat(), five_days_out.isoformat(), "limited to 5"),
        (five_days_out.isoformat(), five_days_out.isoformat(), "five-day forecast"),
    ]
    for start, end, message in cases:
        try:
            validate_date_range(start, end, today=today)
        except ValidationError as exc:
            assert message in exc.message
        else:
            raise AssertionError(f"Expected date validation error: {message}")

    assert validate_date_range(
        today.isoformat(),
        (today + timedelta(days=4)).isoformat(),
        today=today,
    )["days"] == 5


def test_openweather_forecast_is_adapted_for_the_client():
    service = FixtureOpenWeather(_forecast_for_next_five_days())
    place = {
        "name": "Test City",
        "country": "US",
        "latitude": 40,
        "longitude": -74,
    }

    forecast = service._daily_forecast(service.forecast)
    today = datetime.now(timezone.utc).date().isoformat()
    assert forecast[0]["date"] == today
    assert forecast[0]["temp_max"] == 18
    assert forecast[0]["temp_min"] == 8
    assert forecast[0]["precip"] == 1.2
    assert forecast[0]["precipitation_probability_max"] == 50
    assert forecast[0]["code"] == 63

    today = datetime.now(timezone.utc).date()
    start = today.isoformat()
    end = (today + timedelta(days=1)).isoformat()
    records = asyncio.run(service.fetch_daily(place, start, end))
    assert [item["date"] for item in records] == [start, end]

    current = asyncio.run(service.fetch_current(place))
    assert current["current"]["temperature_2m"] == 20
    assert current["current"]["wind_speed_10m"] == 18
    assert current["current"]["weather_code"] == 63
    assert current["current"]["is_day"] is True
    assert len(current["daily"]["time"]) == 5


def test_openweather_requires_a_key():
    service = WeatherService(api_key="")
    try:
        asyncio.run(
            service.fetch_current(
                {
                    "latitude": 40,
                    "longitude": -74,
                }
            )
        )
    except ValidationError as exc:
        assert exc.status == 503
        assert "OPENWEATHER_API_KEY" in exc.message
    else:
        raise AssertionError("Expected a helpful error when the API key is missing")


def test_weather_api_returns_frontend_shape():
    app = create_app("sqlite+pysqlite:///:memory:", FakeWeather())
    with TestClient(app) as client:
        response = client.get("/api/weather", params={"q": "NYC"})

    assert response.status_code == 200
    data = response.json()
    assert data["place"]["name"] == "New York, NY"
    assert "current" in data
    assert "daily" in data
    assert "timezone" in data


def test_crud_extras_and_exports():
    app = create_app("sqlite+pysqlite:///:memory:", FakeWeather())
    today = datetime.now(timezone.utc).date()
    start = today.isoformat()
    end = (today + timedelta(days=1)).isoformat()
    changed_end = (today + timedelta(days=2)).isoformat()
    with TestClient(app) as client:
        response = client.post(
            "/api/records",
            json={
                "location": "NYC",
                "start_date": start,
                "end_date": end,
            },
        )
        assert response.status_code == 201
        record = response.json()
        assert len(record["daily"]) == 2

        assert client.get("/api/records").json()[0]["id"] == record["id"]
        assert client.get(f"/api/records/{record['id']}").status_code == 200

        response = client.post(
            "/api/records",
            json={
                "location": "Nowhereville",
                "start_date": start,
                "end_date": end,
            },
        )
        assert response.status_code == 404
        assert response.json()["error"] == "not found"

        response = client.put(
            f"/api/records/{record['id']}",
            json={"notes": "trip"},
        )
        assert response.status_code == 200
        assert response.json()["notes"] == "trip"

        response = client.put(
            f"/api/records/{record['id']}",
            json={"location": "Paris", "end_date": changed_end},
        )
        assert response.status_code == 200
        assert response.json()["query"] == "Paris"
        assert response.json()["end_date"] == changed_end
        assert len(response.json()["daily"]) == 2

        response = client.put(
            f"/api/records/{record['id']}",
            json={"latitude": 5},
        )
        assert response.status_code == 400
        assert "error" in response.json()

        extras = client.get(f"/api/records/{record['id']}/extras").json()
        assert "openstreetmap" in extras["map"]["embedUrl"]
        assert "google.com/maps" in extras["map"]["googleMapsUrl"]
        assert "youtube.com" in extras["videos"]["searchUrl"]

        for format in ("json", "csv", "xml", "md", "pdf"):
            response = client.get("/api/export", params={"format": format})
            assert response.status_code == 200, format
            assert len(response.content) > 20, format

        assert client.get("/api/export", params={"format": "docx"}).status_code == 400
        assert client.delete(f"/api/records/{record['id']}").status_code == 204
        assert client.get(f"/api/records/{record['id']}").status_code == 404


def test_request_validation_and_exporter_safety():
    app = create_app("sqlite+pysqlite:///:memory:", FakeWeather())
    with TestClient(app) as client:
        response = client.post("/api/records", json={"location": "Paris"})
        assert response.status_code == 400
        assert response.json()["field"] in {"start_date", "end_date"}

    record = [
        {
            "id": 1,
            "location_name": 'A, "B" <c>',
            "country": "",
            "latitude": 1,
            "longitude": 2,
            "start_date": "x",
            "end_date": "y",
            "notes": '=HYPERLINK("evil")',
            "daily": [
                {"date": "x", "temp_max": 1, "temp_min": 0, "precip": 0}
            ],
        }
    ]
    csv = export_records(record, "csv").decode()
    xml = export_records(record, "xml").decode()
    markdown = export_records(record, "md").decode()
    pdf = export_records(record, "pdf")
    assert '"A, ""B"" <c>"' in csv
    assert "'=HYPERLINK" in csv
    root = ElementTree.fromstring(xml)
    assert root.findtext(".//location") == 'A, "B" <c>'
    assert "| x | 1 | 0 | 0 |" in markdown
    assert pdf.startswith(b"%PDF")
