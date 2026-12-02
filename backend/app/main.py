"""FastAPI application entrypoint."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.api.routes import ws
from app.core.config import get_settings
from app.database.base import Base
from app.database.seed import seed_initial_data
from app.database.session import SessionLocal, engine
from app.middleware import SecurityAndTimingMiddleware
import app.models  # noqa: F401


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    Path(settings.EVIDENCE_DIR).mkdir(parents=True, exist_ok=True)

    # Ensure tables exist when running standalone or after migrations, and seed baseline records.
    if settings.ENVIRONMENT != "test":
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            seed_initial_data(db)
        finally:
            db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="SmartPark AI Backend API",
        description="Intelligent Smart Parking Management Platform REST & WebSocket API",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(SecurityAndTimingMiddleware)

    evidence_dir = Path(settings.EVIDENCE_DIR)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/media/evidence", StaticFiles(directory=str(evidence_dir)), name="evidence_media")

    app.include_router(api_router)
    app.include_router(ws.router)

    @app.get("/", tags=["Root"])
    def root() -> dict[str, str]:
        return {"service": "smart-parking-backend", "status": "ok", "docs": "/docs"}

    return app


app = create_app()
