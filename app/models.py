"""Database models for users, movies, schedules, seats, and reservations."""

from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(512))
    role: Mapped[str] = mapped_column(String(20), default="customer", index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Movie(Base):
    __tablename__ = "movies"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    genre: Mapped[str] = mapped_column(String(80), index=True)
    runtime_minutes: Mapped[int] = mapped_column(Integer)
    poster_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    showtimes: Mapped[list["Showtime"]] = relationship(back_populates="movie")

    __table_args__ = (CheckConstraint("runtime_minutes > 0", name="ck_movie_runtime_positive"),)


class Showtime(Base):
    __tablename__ = "showtimes"

    id: Mapped[int] = mapped_column(primary_key=True)
    movie_id: Mapped[int] = mapped_column(ForeignKey("movies.id"), index=True)
    screen_name: Mapped[str] = mapped_column(String(80), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    total_seats: Mapped[int] = mapped_column(Integer)
    ticket_price_paise: Mapped[int] = mapped_column(Integer)
    is_cancelled: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    movie: Mapped[Movie] = relationship(back_populates="showtimes")
    seats: Mapped[list["ShowtimeSeat"]] = relationship(back_populates="showtime", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="ck_showtime_end_after_start"),
        CheckConstraint("total_seats > 0", name="ck_showtime_seats_positive"),
        CheckConstraint("ticket_price_paise >= 0", name="ck_showtime_price_nonnegative"),
        Index("ix_showtime_screen_schedule", "screen_name", "starts_at", "ends_at"),
    )


class Reservation(Base):
    __tablename__ = "reservations"

    id: Mapped[int] = mapped_column(primary_key=True)
    confirmation_code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    showtime_id: Mapped[int] = mapped_column(ForeignKey("showtimes.id"), index=True)
    seat_labels: Mapped[list[str]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="confirmed", index=True)
    total_paise: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("total_paise >= 0", name="ck_reservation_price_nonnegative"),
        CheckConstraint("status IN ('confirmed', 'cancelled')", name="ck_reservation_status"),
    )


class ShowtimeSeat(Base):
    """Seat inventory for a showtime; one atomic claim can own each seat."""

    __tablename__ = "showtime_seats"

    id: Mapped[int] = mapped_column(primary_key=True)
    showtime_id: Mapped[int] = mapped_column(ForeignKey("showtimes.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(8))
    reservation_id: Mapped[int | None] = mapped_column(ForeignKey("reservations.id"), nullable=True, index=True)

    showtime: Mapped[Showtime] = relationship(back_populates="seats")

    __table_args__ = (UniqueConstraint("showtime_id", "label", name="uq_showtime_seat_label"),)
