import argparse
import os
from pathlib import Path

import uvicorn
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Weather App FastAPI server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()

    uvicorn.run(
        "server.main:app",
        host=args.host,
        port=int(os.getenv("PORT", "4000")),
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
