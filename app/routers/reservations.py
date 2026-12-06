"""Seat reservations, customer history, and cancellation."""

from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.models import Movie, Reservation, Showtime, ShowtimeSeat, User
from app.schemas import ReservationCreate, ReservationOut

router = APIRouter(prefix="/reservations", tags=["Reservations"])


def reservation_to_out(db: Session, reservation: Reservation) -> ReservationOut:
    showtime = db.get(Showtime, reservation.showtime_id)
    movie = db.get(Movie, showtime.movie_id)
    return ReservationOut(
        id=reservation.id,
        confirmation_code=reservation.confirmation_code,
        movie_title=movie.title,
        screen_name=showtime.screen_name,
        starts_at=showtime.starts_at,
        seat_labels=reservation.seat_labels,
        status=reservation.status,
        total_paise=reservation.total_paise,
        created_at=reservation.created_at,
        cancelled_at=reservation.cancelled_at,
    )


@router.get("/admin", response_model=list[ReservationOut])
def all_reservations(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    status_filter: str | None = Query(default=None, pattern="^(confirmed|cancelled)$", alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[ReservationOut]:
    if date_from and date_to and date_to < date_from:
        raise HTTPException(status_code=422, detail="date_to must be on or after date_from")
    statement = select(Reservation).join(Showtime).order_by(Reservation.created_at.desc())
    if date_from:
        statement = statement.where(
            Showtime.starts_at >= datetime.combine(date_from, time.min, tzinfo=UTC)
        )
    if date_to:
        statement = statement.where(
            Showtime.starts_at < datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=UTC)
        )
    if status_filter:
        statement = statement.where(Reservation.status == status_filter)
    statement = statement.limit(limit).offset(offset)
    return [reservation_to_out(db, item) for item in db.scalars(statement)]


@router.post("", response_model=ReservationOut, status_code=status.HTTP_201_CREATED)
def reserve_seats(
    payload: ReservationCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReservationOut:
    showtime = db.get(Showtime, payload.showtime_id)
    if showtime is None or showtime.is_cancelled or not showtime.movie.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Showtime not found")
    starts_at = showtime.starts_at
    if starts_at.tzinfo is None:
        starts_at = starts_at.replace(tzinfo=UTC)
    if starts_at <= datetime.now(UTC):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This showtime has already started")

    reservation = Reservation(
        confirmation_code=uuid4().hex[:10].upper(),
        user_id=user.id,
        showtime_id=showtime.id,
        seat_labels=payload.seat_labels,
        status="confirmed",
        total_paise=showtime.ticket_price_paise * len(payload.seat_labels),
    )
    db.add(reservation)
    db.flush()
    claim = db.execute(
        update(ShowtimeSeat)
        .where(
            ShowtimeSeat.showtime_id == showtime.id,
            ShowtimeSeat.label.in_(payload.seat_labels),
            ShowtimeSeat.reservation_id.is_(None),
        )
        .values(reservation_id=reservation.id)
        .execution_options(synchronize_session=False)
    )
    if claim.rowcount != len(payload.seat_labels):
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="One or more selected seats are unavailable or do not exist",
        )

    db.commit()
    db.refresh(reservation)
    return reservation_to_out(db, reservation)


@router.get("/me", response_model=list[ReservationOut])
def my_reservations(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ReservationOut]:
    reservations = db.scalars(
        select(Reservation)
        .where(Reservation.user_id == user.id)
        .order_by(Reservation.created_at.desc())
    )
    return [reservation_to_out(db, reservation) for reservation in reservations]


@router.get("/{reservation_id}", response_model=ReservationOut)
def get_reservation(
    reservation_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReservationOut:
    reservation = db.get(Reservation, reservation_id)
    if reservation is None or (reservation.user_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reservation not found")
    return reservation_to_out(db, reservation)


@router.post("/{reservation_id}/cancel", response_model=ReservationOut)
def cancel_reservation(
    reservation_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReservationOut:
    reservation = db.get(Reservation, reservation_id)
    if reservation is None or (reservation.user_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reservation not found")
    if reservation.status != "confirmed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Reservation is already cancelled")
    showtime = db.get(Showtime, reservation.showtime_id)
    starts_at = showtime.starts_at
    if starts_at.tzinfo is None:
        starts_at = starts_at.replace(tzinfo=UTC)
    if starts_at <= datetime.now(UTC):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only upcoming reservations can be cancelled")

    reservation.status = "cancelled"
    reservation.cancelled_at = datetime.now(UTC)
    db.execute(
        update(ShowtimeSeat)
        .where(ShowtimeSeat.reservation_id == reservation.id)
        .values(reservation_id=None)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    db.refresh(reservation)
    return reservation_to_out(db, reservation)
