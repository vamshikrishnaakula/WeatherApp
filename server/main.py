import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from sqlalchemy.engine import URL

from server.app.database import Database, mysql_url_from_env
from server.app.errors import ValidationError
from server.app.routes import router
from server.app.weather import WeatherService

SERVER_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SERVER_DIR.parent
load_dotenv(SERVER_DIR / ".env")


def create_app(
    database_url: str | URL | None = None,
    weather_api: WeatherService | None = None,
) -> FastAPI:
    configured_database = (
        database_url
        or os.getenv("DATABASE_URL")
        or mysql_url_from_env()
    )
    weather_service = weather_api or WeatherService()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.database = Database(configured_database)
        app.state.weather = weather_service
        try:
            yield
        finally:
            # Release the database connection pool when the server shuts down.
            app.state.database.close()

    app = FastAPI(title="Weather App API", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)

    @app.exception_handler(ValidationError)
    async def handle_validation_error(
        request: Request,
        exc: ValidationError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status,
            content={"error": exc.message, "field": exc.field},
        )

    @app.exception_handler(HTTPException)
    async def handle_http_error(
        request: Request,
        exc: HTTPException,
    ) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": detail},
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        errors = exc.errors()
        first_error = errors[0] if errors else {}
        location = first_error.get("loc", ())
        field = str(location[-1]) if location else None
        message = first_error.get("msg", "Invalid request")
        return JSONResponse(
            status_code=400,
            content={"error": message, "field": field},
        )

    frontend_dist = PROJECT_DIR / "client" / "dist"
    if frontend_dist.is_dir():
        # Serve the built React app from the same as the API.
        app.mount(
            "/",
            StaticFiles(directory=str(frontend_dist), html=True),
            name="frontend",
        )
    return app


app = create_app()
