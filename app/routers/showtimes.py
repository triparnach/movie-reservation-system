"""Showtime scheduling, conflict checks, and seat availability."""

from datetime import UTC, date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin
from app.models import Movie, Reservation, Showtime, ShowtimeSeat, User
from app.schemas import SeatMapOut, ShowtimeCreate, ShowtimeOut, ShowtimeSeatOut

router = APIRouter(prefix="/showtimes", tags=["Showtimes"])


def _seat_label(index: int) -> str:
    row_number, seat_number = divmod(index, 10)
    letters = ""
    number = row_number + 1
    while number:
        number, remainder = divmod(number - 1, 26)
        letters = chr(65 + remainder) + letters
    return f"{letters}{seat_number + 1}"


def _showtime_out(db: Session, showtime: Showtime) -> ShowtimeOut:
    available = 0 if showtime.is_cancelled else (db.scalar(
        select(func.count(ShowtimeSeat.id)).where(
            ShowtimeSeat.showtime_id == showtime.id,
            ShowtimeSeat.reservation_id.is_(None),
        )
    ) or 0)
    return ShowtimeOut(
        id=showtime.id,
        movie_id=showtime.movie_id,
        movie_title=showtime.movie.title,
        screen_name=showtime.screen_name,
        starts_at=showtime.starts_at,
        ends_at=showtime.ends_at,
        total_seats=showtime.total_seats,
        available_seats=available,
        ticket_price_paise=showtime.ticket_price_paise,
        is_cancelled=showtime.is_cancelled,
    )


@router.get("", response_model=list[ShowtimeOut])
def list_showtimes(
    show_date: date | None = Query(default=None, description="Calendar date in UTC"),
    movie_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
) -> list[ShowtimeOut]:
    statement = (
        select(Showtime)
        .join(Movie)
        .where(Showtime.is_cancelled.is_(False), Movie.is_active.is_(True))
        .order_by(Showtime.starts_at)
    )
    if show_date:
        start = datetime.combine(show_date, time.min, tzinfo=UTC)
        end = start + timedelta(days=1)
        statement = statement.where(Showtime.starts_at >= start, Showtime.starts_at < end)
    if movie_id:
        statement = statement.where(Showtime.movie_id == movie_id)
    return [_showtime_out(db, item) for item in db.scalars(statement)]


@router.post("", response_model=ShowtimeOut, status_code=status.HTTP_201_CREATED)
def create_showtime(
    payload: ShowtimeCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> ShowtimeOut:
    movie = db.get(Movie, payload.movie_id)
    if movie is None or not movie.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active movie not found")

    screen_key = func.lower(Showtime.screen_name) == payload.screen_name.lower()
    conflict = db.scalar(
        select(Showtime.id).where(
            screen_key,
            Showtime.is_cancelled.is_(False),
            Showtime.starts_at < payload.ends_at,
            Showtime.ends_at > payload.starts_at,
        ).limit(1)
    )
    if conflict is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This screen already has an overlapping showtime")

    showtime = Showtime(**payload.model_dump())
    db.add(showtime)
    db.flush()
    db.add_all(
        ShowtimeSeat(showtime_id=showtime.id, label=_seat_label(index))
        for index in range(showtime.total_seats)
    )
    db.commit()
    db.refresh(showtime)
    return _showtime_out(db, showtime)


@router.get("/{showtime_id}/seats", response_model=SeatMapOut)
def get_seat_map(showtime_id: int, db: Session = Depends(get_db)) -> SeatMapOut:
    showtime = db.get(Showtime, showtime_id)
    if showtime is None or showtime.is_cancelled or not showtime.movie.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Showtime not found")
    seats = db.scalars(
        select(ShowtimeSeat).where(ShowtimeSeat.showtime_id == showtime_id).order_by(ShowtimeSeat.id)
    )
    return SeatMapOut(
        showtime_id=showtime.id,
        movie_title=showtime.movie.title,
        screen_name=showtime.screen_name,
        starts_at=showtime.starts_at,
        ticket_price_paise=showtime.ticket_price_paise,
        seats=[ShowtimeSeatOut(label=seat.label, available=seat.reservation_id is None) for seat in seats],
    )


@router.delete("/{showtime_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def cancel_showtime(
    showtime_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> Response:
    showtime = db.get(Showtime, showtime_id)
    if showtime is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Showtime not found")
    if not showtime.is_cancelled:
        reservations = db.scalars(
            select(Reservation).where(
                Reservation.showtime_id == showtime_id,
                Reservation.status == "confirmed",
            )
        )
        for reservation in reservations:
            reservation.status = "cancelled"
            reservation.cancelled_at = datetime.now(UTC)
        db.execute(
            ShowtimeSeat.__table__.update()
            .where(ShowtimeSeat.showtime_id == showtime_id)
            .values(reservation_id=None)
            .execution_options(synchronize_session=False)
        )
        showtime.is_cancelled = True
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
