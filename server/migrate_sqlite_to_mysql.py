import json
import os
import sqlite3
from pathlib import Path

from dotenv import load_dotenv

from server.app.database import Database

SERVER_DIR = Path(__file__).resolve().parent
SQLITE_FILE = SERVER_DIR / "weather.db"
load_dotenv(SERVER_DIR / ".env")


def migrate() -> int:
    if not SQLITE_FILE.exists():
        raise FileNotFoundError(f"SQLite database not found: {SQLITE_FILE}")

    with sqlite3.connect(SQLITE_FILE) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute("SELECT * FROM records ORDER BY id").fetchall()

    database = Database(os.getenv("DATABASE_URL") or None)
    migrated = 0
    try:
        for row in rows:
            if database.get(row["id"]) is not None:
                continue
            database.create(
                {
                    "id": row["id"],
                    "query": row["query"],
                    "location_name": row["location_name"],
                    "country": row["country"],
                    "latitude": row["latitude"],
                    "longitude": row["longitude"],
                    "start_date": row["start_date"],
                    "end_date": row["end_date"],
                    "notes": row["notes"],
                    "daily": json.loads(row["daily_json"]),
                }
            )
            migrated += 1
    finally:
        database.close()

    return migrated


if __name__ == "__main__":
    print(f"Migrated {migrate()} weather record(s) to MySQL.")
