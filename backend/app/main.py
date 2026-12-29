"""Paper Studio backend (feature 2). Run from backend/:

    uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.settings import settings
from app.db.mongo import get_store
from app.routers import factory, papers
from app.services.courses import seed
from app.services.llm import gemini_available, ollama_up


@asynccontextmanager
async def lifespan(_: FastAPI):
    await seed()
    yield


app = FastAPI(title="Paper Studio API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def readable_422(_: Request, exc: RequestValidationError):
    """The screen shows `detail` as text, so turn Pydantic's list into one line."""
    parts = []
    for err in exc.errors():
        where = ".".join(str(x) for x in err.get("loc", []) if x not in ("body", "query"))
        parts.append(f"{where}: {err.get('msg')}" if where else err.get("msg", "Invalid input"))
    return JSONResponse(status_code=422, content={"detail": "; ".join(parts)})


app.include_router(papers.router, prefix="/api/v1")
app.include_router(factory.router, prefix="/api/v1")
app.include_router(factory.usage_router, prefix="/api/v1")


@app.get("/api/v1/health")
async def health():
    return {
        "database": await get_store().ping(),
        "ollama": await ollama_up(),
        "question_model": settings.question_model,
        "card_model": settings.card_model,
        "gemini_fallback": gemini_available(),
    }
