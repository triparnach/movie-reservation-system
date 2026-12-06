"""Movie catalogue and administrator management."""

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin
from app.models import Movie, Showtime, User
from app.schemas import MovieCreate, MovieOut, MovieUpdate

router = APIRouter(prefix="/movies", tags=["Movies"])


@router.get("", response_model=list[MovieOut])
def list_movies(
    q: str | None = Query(default=None, max_length=100),
    genre: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[Movie]:
    statement = select(Movie).where(Movie.is_active.is_(True)).order_by(Movie.title).limit(limit).offset(offset)
    if q:
        statement = statement.where(Movie.title.ilike(f"%{q.strip()}%"))
    if genre:
        statement = statement.where(Movie.genre.ilike(genre.strip()))
    return list(db.scalars(statement))


@router.get("/{movie_id}", response_model=MovieOut)
def get_movie(movie_id: int, db: Session = Depends(get_db)) -> Movie:
    movie = db.get(Movie, movie_id)
    if movie is None or not movie.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Movie not found")
    return movie


@router.post("", response_model=MovieOut, status_code=status.HTTP_201_CREATED)
def create_movie(
    payload: MovieCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> Movie:
    movie = Movie(**payload.model_dump())
    db.add(movie)
    db.commit()
    db.refresh(movie)
    return movie


@router.patch("/{movie_id}", response_model=MovieOut)
def update_movie(
    movie_id: int,
    payload: MovieUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> Movie:
    movie = db.get(Movie, movie_id)
    if movie is None or not movie.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Movie not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(movie, key, value.strip() if isinstance(value, str) else value)
    db.commit()
    db.refresh(movie)
    return movie


@router.delete("/{movie_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def deactivate_movie(
    movie_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> Response:
    movie = db.get(Movie, movie_id)
    if movie is None or not movie.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Movie not found")
    upcoming_showtime = db.scalar(
        select(Showtime.id)
        .where(
            Showtime.movie_id == movie_id,
            Showtime.is_cancelled.is_(False),
            Showtime.starts_at > datetime.now(UTC),
        )
        .limit(1)
    )
    if upcoming_showtime is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cancel or complete upcoming showtimes before deactivating this movie",
        )
    movie.is_active = False
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
