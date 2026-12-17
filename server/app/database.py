import os
import re
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
    func,
    select,
)
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    pass


class WeatherRecord(Base):
    __tablename__ = "weather_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    query: Mapped[str] = mapped_column(String(120), nullable=False)
    location_name: Mapped[str] = mapped_column(String(255), nullable=False)
    country: Mapped[str | None] = mapped_column(String(100))
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.now,
        server_default=func.current_timestamp(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.now,
        server_default=func.current_timestamp(),
        onupdate=datetime.now,
    )
    daily_weather: Mapped[list["DailyWeather"]] = relationship(
        back_populates="record",
        cascade="all, delete-orphan",
        order_by="DailyWeather.day",
        lazy="selectin",
    )


class DailyWeather(Base):
    __tablename__ = "daily_weather"

    record_id: Mapped[int] = mapped_column(
        ForeignKey("weather_records.id", ondelete="CASCADE"),
        primary_key=True,
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    temp_max: Mapped[float | None] = mapped_column(Float)
    temp_min: Mapped[float | None] = mapped_column(Float)
    precip: Mapped[float | None] = mapped_column(Float)
    code: Mapped[int | None] = mapped_column(Integer)
    record: Mapped[WeatherRecord] = relationship(back_populates="daily_weather")


def mysql_url_from_env() -> URL:
    return URL.create(
        "mysql+pymysql",
        username=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        database=os.getenv("MYSQL_DATABASE", "weather_app"),
    )


def _create_database_if_missing(url: URL) -> None:
    name = url.database
    if not name or not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError("MYSQL_DATABASE must contain only letters, numbers, or underscores")

    server_url = URL.create(
        drivername=url.drivername,
        username=url.username,
        password=url.password,
        host=url.host,
        port=url.port,
        query=url.query,
    )
    server_engine = create_engine(server_url, pool_pre_ping=True)
    try:
        with server_engine.begin() as connection:
            connection.exec_driver_sql(
                f"CREATE DATABASE IF NOT EXISTS `{name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        server_engine.dispose()


def _record_data(record: WeatherRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "query": record.query,
        "location_name": record.location_name,
        "country": record.country,
        "latitude": record.latitude,
        "longitude": record.longitude,
        "start_date": record.start_date.isoformat(),
        "end_date": record.end_date.isoformat(),
        "notes": record.notes,
        "daily": [
            {
                "date": item.day.isoformat(),
                "temp_max": item.temp_max,
                "temp_min": item.temp_min,
                "precip": item.precip,
                "code": item.code,
            }
            for item in record.daily_weather
        ],
        "created_at": record.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        "updated_at": record.updated_at.strftime("%Y-%m-%d %H:%M:%S"),
    }


class Database:
    def __init__(self, database_url: str | URL | None = None):
        url = make_url(database_url) if isinstance(database_url, str) else database_url
        url = url or mysql_url_from_env()

        if url.get_backend_name() == "mysql":
            _create_database_if_missing(url)

        engine_options: dict[str, Any] = {"pool_pre_ping": True}
        if url.get_backend_name() == "sqlite":
            engine_options["connect_args"] = {"check_same_thread": False}
            if url.database in (None, "", ":memory:"):
                engine_options["poolclass"] = StaticPool

        self.engine = create_engine(url, **engine_options)
        Base.metadata.create_all(self.engine)
        self.sessions = sessionmaker(self.engine, expire_on_commit=False)

    def close(self) -> None:
        self.engine.dispose()

    @staticmethod
    def _daily_items(record: dict[str, Any]) -> list[DailyWeather]:
        return [
            DailyWeather(
                day=date.fromisoformat(item["date"]),
                temp_max=item.get("temp_max"),
                temp_min=item.get("temp_min"),
                precip=item.get("precip"),
                code=item.get("code"),
            )
            for item in record["daily"]
        ]

    def create(self, record: dict[str, Any]) -> dict[str, Any]:
        with self.sessions.begin() as session:
            saved = WeatherRecord(
                id=record.get("id"),
                query=record["query"],
                location_name=record["location_name"],
                country=record.get("country"),
                latitude=record["latitude"],
                longitude=record["longitude"],
                start_date=date.fromisoformat(record["start_date"]),
                end_date=date.fromisoformat(record["end_date"]),
                notes=record.get("notes", ""),
                daily_weather=self._daily_items(record),
            )
            session.add(saved)
            session.flush()
            return _record_data(saved)

    def get(self, record_id: int) -> dict[str, Any] | None:
        with self.sessions() as session:
            record = session.get(WeatherRecord, record_id)
            return _record_data(record) if record is not None else None

    def list(self) -> list[dict[str, Any]]:
        with self.sessions() as session:
            records = session.scalars(
                select(WeatherRecord).order_by(WeatherRecord.id.desc())
            ).all()
            return [_record_data(record) for record in records]

    def update(self, record_id: int, fields: dict[str, Any]) -> dict[str, Any] | None:
        with self.sessions.begin() as session:
            record = session.get(WeatherRecord, record_id)
            if record is None:
                return None

            for name in (
                "query",
                "location_name",
                "country",
                "latitude",
                "longitude",
                "notes",
            ):
                if name in fields:
                    setattr(record, name, fields[name])
            if "start_date" in fields:
                record.start_date = date.fromisoformat(fields["start_date"])
            if "end_date" in fields:
                record.end_date = date.fromisoformat(fields["end_date"])
            if "daily" in fields:
                record.daily_weather = self._daily_items(fields)

            session.flush()
            return _record_data(record)

    def delete(self, record_id: int) -> bool:
        with self.sessions.begin() as session:
            record = session.get(WeatherRecord, record_id)
            if record is None:
                return False
            session.delete(record)
            return True
