import os
from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx

from .errors import ValidationError

_OPENWEATHER_URL = "https://api.openweathermap.org"
_NOMINATIM_URL = "https://nominatim.openstreetmap.org"
_USER_AGENT = {"User-Agent": "weather-app/1.0"}


def _wmo_code(openweather_code: int) -> int:
    if 200 <= openweather_code < 300:
        return 95
    if 300 <= openweather_code < 400:
        return 55 if openweather_code >= 321 else 51
    if openweather_code == 511:
        return 66
    if 500 <= openweather_code < 600:
        if openweather_code <= 500:
            return 61
        if openweather_code == 501:
            return 63
        if openweather_code <= 504:
            return 65
        return {520: 80, 521: 81, 522: 82, 531: 82}.get(openweather_code, 81)
    if 600 <= openweather_code < 700:
        return {
            600: 71,
            601: 73,
            602: 75,
            611: 77,
            612: 77,
            613: 77,
            615: 71,
            616: 73,
            620: 85,
            621: 85,
            622: 86,
        }.get(openweather_code, 71)
    if 700 <= openweather_code < 800:
        return 45
    if openweather_code == 800:
        return 0
    if openweather_code == 801:
        return 1
    if openweather_code == 802:
        return 2
    if 803 <= openweather_code <= 804:
        return 3
    return 3


class WeatherService:
    def __init__(self, api_key: str | None = None):
        self.api_key = (
            api_key if api_key is not None else os.getenv("OPENWEATHER_API_KEY")
        )

    async def _get_json(
        self,
        url: str,
        params: dict[str, Any],
        *,
        use_api_key: bool = True,
    ) -> Any:
        if use_api_key and not self.api_key:
            raise ValidationError(
                "Set OPENWEATHER_API_KEY in server/.env before requesting weather.",
                status=503,
            )

        request_params = dict(params)
        if use_api_key:
            request_params["appid"] = self.api_key

        try:
            async with httpx.AsyncClient(
                headers=_USER_AGENT,
                timeout=8,
            ) as client:
                response = await client.get(url, params=request_params)
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException as exc:
            raise ValidationError(
                "OpenWeatherMap took too long to respond. Try again shortly.",
                status=502,
            ) from exc
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status == 401:
                message = "OpenWeatherMap rejected the API key. Check OPENWEATHER_API_KEY."
            elif status == 429:
                message = "OpenWeatherMap's request limit has been reached. Try again later."
            elif status == 404:
                message = "OpenWeatherMap could not find that location."
            else:
                message = f"OpenWeatherMap returned an error ({status})."
            raise ValidationError(message, status=502 if status != 404 else 404) from exc
        except httpx.RequestError as exc:
            raise ValidationError(
                "Could not reach OpenWeatherMap. Check your connection and try again.",
                status=502,
            ) from exc
        except ValueError as exc:
            raise ValidationError(
                "OpenWeatherMap returned an unreadable response.",
                status=502,
            ) from exc

    async def _get_nominatim(self, params: dict[str, Any]) -> Any:
        try:
            async with httpx.AsyncClient(
                headers=_USER_AGENT,
                timeout=8,
            ) as client:
                response = await client.get(
                    f"{_NOMINATIM_URL}/search",
                    params={
                        "format": "jsonv2",
                        "limit": 1,
                        "addressdetails": 1,
                        **params,
                    },
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as exc:
            raise ValidationError(
                f"OpenStreetMap lookup failed ({exc.response.status_code}).",
                status=502,
            ) from exc
        except (httpx.RequestError, ValueError) as exc:
            raise ValidationError(
                "Could not reach the location lookup service.",
                status=502,
            ) from exc

    @staticmethod
    def _place(name: str, country: str | None, lat: float, lon: float) -> dict[str, Any]:
        return {
            "name": name,
            "country": country,
            "latitude": lat,
            "longitude": lon,
        }

    async def geocode(self, location: dict[str, Any]) -> dict[str, Any]:
        if location["type"] == "coords":
            try:
                result = await self._get_json(
                    f"{_OPENWEATHER_URL}/geo/1.0/reverse",
                    {
                        "lat": location["lat"],
                        "lon": location["lon"],
                        "limit": 1,
                    },
                )
            except ValidationError as exc:
                if exc.status != 404:
                    raise
                result = []
            if result:
                item = result[0]
                name = ", ".join(
                    value for value in (item.get("name"), item.get("state")) if value
                )
                return self._place(
                    name,
                    item.get("country"),
                    item["lat"],
                    item["lon"],
                )
            return self._place(
                location["query"],
                None,
                location["lat"],
                location["lon"],
            )

        if location["type"] == "postal":
            try:
                result = await self._get_json(
                    f"{_OPENWEATHER_URL}/geo/1.0/zip",
                    {
                        "zip": (
                            f'{location["query"]},{location["country"]}'
                        )
                    },
                )
                if result:
                    return self._place(
                        result["name"],
                        result.get("country"),
                        result["lat"],
                        result["lon"],
                    )
            except ValidationError as exc:
                if exc.status != 404:
                    raise

        results = await self._get_json(
            f"{_OPENWEATHER_URL}/geo/1.0/direct",
            {"q": location["query"], "limit": 1},
        )
        if results:
            item = results[0]
            name = ", ".join(
                value for value in (item.get("name"), item.get("state")) if value
            )
            return self._place(name, item.get("country"), item["lat"], item["lon"])

        # The free geocoder is aimed at cities and postal codes; use OSM for landmarks.
        results = await self._get_nominatim({"q": location["query"]})
        if results:
            item = results[0]
            name = ", ".join(item["display_name"].split(",")[:2]).strip()
            return self._place(
                name,
                item.get("address", {}).get("country"),
                float(item["lat"]),
                float(item["lon"]),
            )

        raise ValidationError(
            f'Couldn\'t find "{location["query"]}". Try a city, postal code, '
            'landmark, or "lat, lon".',
            "location",
            404,
        )

    @staticmethod
    def _daily_forecast(
        response: dict[str, Any],
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        entries = response.get("list", [])
        offset = int(response.get("city", {}).get("timezone", 0))
        by_date: dict[str, list[dict[str, Any]]] = {}

        # Forecast timestamps are UTC; group them by the location's local date.
        for entry in entries:
            local_time = datetime.fromtimestamp(
                int(entry["dt"]) + offset,
                tz=timezone.utc,
            )
            by_date.setdefault(local_time.date().isoformat(), []).append(entry)

        daily = []
        for forecast_date, day_entries in by_date.items():
            highs = []
            lows = []
            precipitation = 0.0
            probabilities = []
            for entry in day_entries:
                main = entry.get("main", {})
                temperature = main.get("temp")
                high = main.get("temp_max")
                low = main.get("temp_min")
                if high is None:
                    high = temperature
                if low is None:
                    low = temperature
                if high is not None:
                    highs.append(high)
                if low is not None:
                    lows.append(low)

                rain = (entry.get("rain") or {}).get("3h", 0)
                snow = (entry.get("snow") or {}).get("3h", 0)
                precipitation += rain + snow
                probabilities.append(entry.get("pop") or 0)

            # Use the closest forecast to noon for the icon, but use every period
            # to calculate the day's high, low, and precipitation.
            midday = min(
                day_entries,
                key=lambda entry: abs(
                    datetime.fromtimestamp(
                        int(entry["dt"]) + offset,
                        tz=timezone.utc,
                    ).hour - 12
                ),
            )
            condition = (midday.get("weather") or [{}])[0]
            daily.append(
                {
                    "date": forecast_date,
                    "temp_max": max(highs) if highs else None,
                    "temp_min": min(lows) if lows else None,
                    "precip": round(precipitation, 2),
                    "code": _wmo_code(int(condition.get("id") or 804)),
                    "precipitation_probability_max": round(
                        max(probabilities, default=0) * 100
                    ),
                }
            )

        daily.sort(key=lambda item: item["date"])
        return daily[:limit] if limit is not None else daily

    async def _get_forecast(self, place: dict[str, Any]) -> dict[str, Any]:
        return await self._get_json(
            f"{_OPENWEATHER_URL}/data/2.5/forecast",
            {
                "lat": place["latitude"],
                "lon": place["longitude"],
                "units": "metric",
            },
        )

    async def fetch_daily(
        self,
        place: dict[str, Any],
        start: str,
        end: str,
    ) -> list[dict[str, Any]]:
        forecast = await self._get_forecast(place)
        available = {
            item["date"]: item
            for item in self._daily_forecast(forecast)
        }
        requested = [
            (date.fromisoformat(start) + timedelta(days=offset)).isoformat()
            for offset in range((date.fromisoformat(end) - date.fromisoformat(start)).days + 1)
        ]
        missing = [day for day in requested if day not in available]
        if missing:
            raise ValidationError(
                "The free five-day forecast has no data for "
                f"{', '.join(missing)}. Choose dates within the available forecast.",
                "start_date",
            )

        return [
            {
                "date": day,
                "temp_max": available[day]["temp_max"],
                "temp_min": available[day]["temp_min"],
                "precip": available[day]["precip"],
                "code": available[day]["code"],
            }
            for day in requested
        ]

    async def fetch_current(self, place: dict[str, Any]) -> dict[str, Any]:
        coordinates = {
            "lat": place["latitude"],
            "lon": place["longitude"],
            "units": "metric",
        }
        current_data = await self._get_json(
            f"{_OPENWEATHER_URL}/data/2.5/weather",
            coordinates,
        )
        forecast_data = await self._get_forecast(place)
        forecast = self._daily_forecast(forecast_data, limit=5)
        if not forecast:
            raise ValidationError(
                "OpenWeatherMap returned no forecast data for this location.",
                status=502,
            )

        current = current_data.get("main", {})
        current_weather = (current_data.get("weather") or [{}])[0]
        wind_speed = current_data.get("wind", {}).get("speed")
        timezone_offset = int(
            current_data.get(
                "timezone",
                forecast_data.get("city", {}).get("timezone", 0),
            )
        )
        sunrise = current_data.get("sys", {}).get("sunrise")
        sunset = current_data.get("sys", {}).get("sunset")
        timestamp = current_data.get("dt")
        if sunrise is not None and sunset is not None and timestamp is not None:
            is_day = sunrise <= timestamp < sunset
        else:
            is_day = current_weather.get("icon", "").endswith("d")

        sign = "+" if timezone_offset >= 0 else "-"
        hours, seconds = divmod(abs(timezone_offset), 3600)
        minutes = seconds // 60
        timezone_name = f"UTC{sign}{hours:02}:{minutes:02}"

        return {
            "current": {
                "temperature_2m": current.get("temp"),
                "apparent_temperature": current.get("feels_like"),
                "relative_humidity_2m": current.get("humidity"),
                # The UI displays km/h; OpenWeatherMap's metric wind speed is m/s.
                "wind_speed_10m": (
                    round(wind_speed * 3.6, 1) if wind_speed is not None else None
                ),
                "weather_code": _wmo_code(int(current_weather.get("id") or 804)),
                "is_day": is_day,
            },
            "daily": {
                "time": [item["date"] for item in forecast],
                "temperature_2m_max": [item["temp_max"] for item in forecast],
                "temperature_2m_min": [item["temp_min"] for item in forecast],
                "weather_code": [item["code"] for item in forecast],
                "precipitation_probability_max": [
                    item["precipitation_probability_max"] for item in forecast
                ],
            },
            "timezone": timezone_name,
        }
