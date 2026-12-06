"""Administrator reservation, capacity, and revenue reports."""

from datetime import UTC, date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin
from app.models import Movie, Reservation, Showtime, ShowtimeSeat, User
from app.schemas import ReservationReport, ShowtimeReport

router = APIRouter(prefix="/admin/reports", tags=["Admin Reports"])


@router.get("/reservations", response_model=ReservationReport)
def reservation_report(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> ReservationReport:
    if date_from and date_to and date_to < date_from:
        raise HTTPException(status_code=422, detail="date_to must be on or after date_from")

    statement = select(Showtime).join(Movie).where(Movie.is_active.is_(True)).order_by(Showtime.starts_at)
    if date_from:
        statement = statement.where(
            Showtime.starts_at >= datetime.combine(date_from, time.min, tzinfo=UTC)
        )
    if date_to:
        end_exclusive = datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=UTC)
        statement = statement.where(Showtime.starts_at < end_exclusive)

    rows: list[ShowtimeReport] = []
    for showtime in db.scalars(statement):
        reserved = db.scalar(
            select(func.count(ShowtimeSeat.id)).where(
                ShowtimeSeat.showtime_id == showtime.id,
                ShowtimeSeat.reservation_id.is_not(None),
            )
        ) or 0
        revenue = db.scalar(
            select(func.coalesce(func.sum(Reservation.total_paise), 0)).where(
                Reservation.showtime_id == showtime.id,
                Reservation.status == "confirmed",
            )
        ) or 0
        rows.append(
            ShowtimeReport(
                showtime_id=showtime.id,
                movie_title=showtime.movie.title,
                screen_name=showtime.screen_name,
                starts_at=showtime.starts_at,
                capacity=showtime.total_seats,
                reserved_seats=reserved,
                available_seats=0 if showtime.is_cancelled else max(showtime.total_seats - reserved, 0),
                gross_revenue_paise=revenue,
                is_cancelled=showtime.is_cancelled,
            )
        )

    return ReservationReport(
        date_from=date_from,
        date_to=date_to,
        total_showtimes=len(rows),
        total_capacity=sum(row.capacity for row in rows),
        reserved_seats=sum(row.reserved_seats for row in rows),
        available_seats=sum(row.available_seats for row in rows),
        gross_revenue_paise=sum(row.gross_revenue_paise for row in rows),
        showtimes=rows,
    )
