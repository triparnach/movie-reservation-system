"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI

from app import models  # Ensure model metadata is loaded before table creation.
from app.database import Base, engine
from app.routers import auth, movies, reports, reservations, showtimes, users


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Movie Reservation System API",
    description="Browse movies, schedule showtimes, reserve seats, and review capacity and revenue reports.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(movies.router)
app.include_router(showtimes.router)
app.include_router(reservations.router)
app.include_router(reports.router)
app.include_router(users.router)


@app.get("/health", tags=["System"])
def health() -> dict[str, str]:
    return {"status": "ok"}
