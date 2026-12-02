"""Central FastAPI API router aggregation."""

from fastapi import APIRouter

from app.api.routes import (
    ai_internal,
    analytics,
    auth,
    health,
    notifications,
    occupancy,
    reservations,
    rules,
    security_events,
    slots,
    users,
    vehicles,
    video_sources,
)

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(vehicles.router)
api_router.include_router(slots.router)
api_router.include_router(reservations.router)
api_router.include_router(occupancy.router)
api_router.include_router(security_events.router)
api_router.include_router(video_sources.router)
api_router.include_router(rules.router)
api_router.include_router(notifications.router)
api_router.include_router(analytics.router)
api_router.include_router(health.router)
api_router.include_router(ai_internal.router)
