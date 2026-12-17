"""FastAPI application factory mounting Shared Core and integrated modules."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.event_bus import event_bus
from app.core.router import router as core_router
from app.modules.ee01_learning.adaptive_engine import on_intervention_assigned
from app.modules.ee01_learning.mastery_engine import on_assessment_processed
from app.modules.ee01_learning.router import router as ee01_router
from app.modules.ee01_learning.seed_cs301 import seed_golden_ee01


def register_event_handlers() -> None:
    """Subscribe module handlers on the shared in-process event bus."""
    event_bus.subscribe("AssessmentProcessed", on_assessment_processed)
    event_bus.subscribe("InterventionAssigned", on_intervention_assigned)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    register_event_handlers()
    db = SessionLocal()
    try:
        seed_golden_ee01(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(core_router, prefix=settings.api_prefix)
    app.include_router(ee01_router, prefix=settings.api_prefix)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "module": "ee01_learning"}

    return app


app = create_app()
