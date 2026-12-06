"""Validated request and response models."""

import re
from datetime import UTC, date, datetime

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UserCreate(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=10, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address")
        return value

    @field_validator("full_name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Name must contain at least two characters")
        return value


class UserOut(ORMModel):
    id: int
    email: str
    full_name: str
    role: str
    created_at: datetime


class RoleUpdate(BaseModel):
    role: Literal["customer", "admin"]


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MovieCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    genre: str = Field(min_length=1, max_length=80)
    runtime_minutes: int = Field(gt=0, le=600)
    poster_url: str | None = Field(default=None, max_length=1000)

    @field_validator("title", "genre")
    @classmethod
    def trim_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value


class MovieUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    genre: str | None = Field(default=None, min_length=1, max_length=80)
    runtime_minutes: int | None = Field(default=None, gt=0, le=600)
    poster_url: str | None = Field(default=None, max_length=1000)


class MovieOut(ORMModel):
    id: int
    title: str
    description: str
    genre: str
    runtime_minutes: int
    poster_url: str | None
    is_active: bool
    created_at: datetime


class ShowtimeCreate(BaseModel):
    movie_id: int = Field(gt=0)
    screen_name: str = Field(min_length=1, max_length=80)
    starts_at: datetime
    ends_at: datetime
    total_seats: int = Field(default=80, ge=10, le=500)
    ticket_price_paise: int = Field(ge=0, le=10_000_000)

    @field_validator("starts_at", "ends_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Use an ISO 8601 datetime with a timezone, such as +05:30 or Z")
        return value.astimezone(UTC)

    @field_validator("screen_name")
    @classmethod
    def trim_screen(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Screen name cannot be blank")
        return value

    @model_validator(mode="after")
    def validate_schedule(self) -> "ShowtimeCreate":
        if self.ends_at <= self.starts_at:
            raise ValueError("Showtime end must be after its start")
        if self.starts_at <= datetime.now(UTC):
            raise ValueError("Showtime must be scheduled in the future")
        return self


class ShowtimeOut(BaseModel):
    id: int
    movie_id: int
    movie_title: str
    screen_name: str
    starts_at: datetime
    ends_at: datetime
    total_seats: int
    available_seats: int
    ticket_price_paise: int
    is_cancelled: bool


class ShowtimeSeatOut(BaseModel):
    label: str
    available: bool


class SeatMapOut(BaseModel):
    showtime_id: int
    movie_title: str
    screen_name: str
    starts_at: datetime
    ticket_price_paise: int
    seats: list[ShowtimeSeatOut]


class ReservationCreate(BaseModel):
    showtime_id: int = Field(gt=0)
    seat_labels: list[str] = Field(min_length=1, max_length=10)

    @field_validator("seat_labels")
    @classmethod
    def normalize_seats(cls, values: list[str]) -> list[str]:
        normalized = [value.strip().upper() for value in values]
        if any(not value for value in normalized):
            raise ValueError("Seat labels cannot be blank")
        if len(set(normalized)) != len(normalized):
            raise ValueError("Each seat can only be selected once")
        return normalized


class ReservationOut(BaseModel):
    id: int
    confirmation_code: str
    movie_title: str
    screen_name: str
    starts_at: datetime
    seat_labels: list[str]
    status: str
    total_paise: int
    created_at: datetime
    cancelled_at: datetime | None


class ShowtimeReport(BaseModel):
    showtime_id: int
    movie_title: str
    screen_name: str
    starts_at: datetime
    capacity: int
    reserved_seats: int
    available_seats: int
    gross_revenue_paise: int
    is_cancelled: bool


class ReservationReport(BaseModel):
    date_from: date | None
    date_to: date | None
    total_showtimes: int
    total_capacity: int
    reserved_seats: int
    available_seats: int
    gross_revenue_paise: int
    showtimes: list[ShowtimeReport]

