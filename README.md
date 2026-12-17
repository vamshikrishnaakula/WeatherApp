# Weather App

React frontend and FastAPI backend for current weather, forecasts, and saved weather records.
OpenWeatherMap provides current conditions, geocoding, and the five-day forecast.
OpenStreetMap Nominatim is used as a fallback for landmarks that OpenWeatherMap doesn't find.

## Requirements

- Python 3.10+
- Node.js 18+ and npm
- MySQL 8+

## Install

Create an OpenWeatherMap API key, then add it to `server/.env` as `OPENWEATHER_API_KEY`.
Copy `server/.env.example` if you don't have an `.env` file yet. Don't commit the key.
Set `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, and `MYSQL_DATABASE`
in `server/.env` to match your local MySQL account. The app creates the database and
tables on startup; the configured MySQL user needs permission to create a database.

From the project directory, install the Python backend and JavaScript frontend dependencies:

```powershell
python -m pip install -r server\requirements.txt
npm --prefix client install
```

## Development

Open two terminals in the project directory. Start the FastAPI backend in the first:

```powershell
python -m server.run --reload
```

Start the React development server in the second:

```powershell
npm --prefix client run dev
```

Open http://localhost:5173. Vite proxies `/api` requests to FastAPI on port 4000.
The backend port can be changed with `PORT` in `server/.env`.

For a single production-style server:

```powershell
npm --prefix client run build
python -m server.run --host 0.0.0.0
```

Then open http://localhost:4000.

## Persistence and API

MySQL stores saved lookups in the `weather_app` database. It creates a `weather_records`
table for each saved lookup and a related `daily_weather` table for its forecast days.
If you still have a legacy `server/weather.db`, copy its records to MySQL before removing it:

```powershell
python -m server.migrate_sqlite_to_mysql
```

The migration skips record IDs that already exist in MySQL. The SQLite file in this
workspace was removed after its saved record was migrated.
The free OpenWeatherMap plan supports current weather and a five-day forecast, not historical
weather. Saved date ranges are therefore limited to available forecast dates. See the
[OpenWeatherMap pricing page](https://openweathermap.org/price) for One Call access and
historical data. Set `YOUTUBE_API_KEY` in `server/.env` to enable embedded videos; the YouTube
search link works without it.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/weather?q=Paris` | Current conditions and five-day forecast |
| `POST` | `/api/records` | Geocode location, fetch date-range weather, and save it |
| `GET` | `/api/records` | List saved weather records |
| `GET` | `/api/records/{id}` | Read one saved record |
| `PUT` | `/api/records/{id}` | Update notes, location, or date range |
| `DELETE` | `/api/records/{id}` | Delete a saved record |
| `GET` | `/api/records/{id}/extras` | Map links and related YouTube results |
| `GET` | `/api/export?format=csv` | Download all records in an export format |

Supported export formats are JSON, CSV, XML, Markdown, and PDF. Add `&id=3` to export one
record. Date ranges must fit within the available five-day forecast.

Weather data is fetched from OpenWeatherMap's [current weather](https://openweathermap.org/current)
and [five-day forecast](https://openweathermap.org/forecast5) APIs. Locations are resolved with
its [Geocoding API](https://openweathermap.org/api/geocoding-api).

## Tests

```powershell
python -m pytest server\test_main.py -q
```

The backend tests use a fake weather service, so they do not depend on network access.
