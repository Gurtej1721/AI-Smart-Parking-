"""Standalone database seed script for local setup and Docker initialization."""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.base import Base  # noqa: E402
from app.database.seed import seed_initial_data  # noqa: E402
from app.database.session import SessionLocal, engine  # noqa: E402
import app.models  # noqa: E402, F401


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_initial_data(db)
    print("Database seeded successfully.")


if __name__ == "__main__":
    main()
