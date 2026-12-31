"""Room availability and the only code that saves or moves a booking.

A booking holds its room from the first night to the last one. Every write
locks the room type first, so two callers can never take the same last room.
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from difflib import get_close_matches

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Reservation, RoomType

HOLDING = ("requested", "confirmed")
MAX_NIGHTS = 30
MAX_DAYS_AHEAD = 365
OTHER_DATES_WITHIN = 10


@dataclass(frozen=True)
class Stay:
    check_in: date
    check_out: date

    @property
    def nights(self) -> int:
        return (self.check_out - self.check_in).days

    def moved(self, days: int) -> Stay:
        shift = timedelta(days=days)
        return Stay(self.check_in + shift, self.check_out + shift)


def today() -> date:
    return datetime.now(timezone.utc).date()


def check_dates(stay: Stay) -> None:
    problem = None
    if stay.nights < 1:
        problem = "The stay must be at least one night"
    elif stay.nights > MAX_NIGHTS:
        problem = f"The stay can be at most {MAX_NIGHTS} nights"
    elif stay.check_in < today():
        problem = "The check-in date is in the past"
    elif stay.check_in > today() + timedelta(days=MAX_DAYS_AHEAD):
        problem = "Bookings open one year ahead"
    if problem:
        raise HTTPException(status_code=422, detail=problem)


def rooms_free(total: int, taken: Iterable[Stay], stay: Stay) -> int:
    """Free rooms for the whole stay, which is the count on its fullest night."""
    taken = list(taken)
    nights = (stay.check_in + timedelta(days=n) for n in range(stay.nights))
    fullest = max(sum(t.check_in <= night < t.check_out for t in taken) for night in nights)
    return max(total - fullest, 0)


def nearest_free(
    total: int, taken: Iterable[Stay], stay: Stay, earliest: date, limit: int = 2
) -> list[Stay]:
    """The closest dates with the same number of nights and a free room."""
    taken = list(taken)
    found: list[Stay] = []
    for distance in range(1, OTHER_DATES_WITHIN + 1):
        for days in (distance, -distance):
            option = stay.moved(days)
            if option.check_in >= earliest and rooms_free(total, taken, option):
                found.append(option)
                if len(found) == limit:
                    return found
    return found


def same_guest(said: str, booked: str) -> bool:
    """True if every part of the booked name was said, allowing for small hearing mistakes."""
    heard = re.findall(r"\w+", said.lower())
    parts = re.findall(r"\w+", booked.lower())
    return bool(parts) and all(get_close_matches(part, heard, n=1, cutoff=0.75) for part in parts)


def stays_between(
    session: Session, room_type_ids: Iterable[int], start: date, end: date, skip: int | None = None
) -> dict[int, list[Stay]]:
    ids = list(room_type_ids)
    stays: dict[int, list[Stay]] = {room_type_id: [] for room_type_id in ids}
    rows = session.execute(
        select(Reservation.room_type_id, Reservation.check_in, Reservation.check_out).where(
            Reservation.room_type_id.in_(ids),
            Reservation.status.in_(HOLDING),
            Reservation.check_in < end,
            Reservation.check_out > start,
            Reservation.id != (skip or 0),
        )
    )
    for room_type_id, check_in, check_out in rows:
        stays[room_type_id].append(Stay(check_in, check_out))
    return stays


def room_types(session: Session, workspace_id: int) -> list[RoomType]:
    return list(
        session.scalars(
            select(RoomType)
            .where(RoomType.workspace_id == workspace_id)
            .order_by(RoomType.nightly_rate, RoomType.id)
        )
    )


@dataclass(frozen=True)
class Offer:
    room: RoomType
    free: int
    other_dates: list[Stay]


def offers(session: Session, workspace_id: int, stay: Stay, guests: int) -> list[Offer]:
    """Every room type that fits the guests, with the nearest free dates where it is full."""
    check_dates(stay)
    rooms = [r for r in room_types(session, workspace_id) if r.max_guests >= guests]
    margin = timedelta(days=OTHER_DATES_WITHIN)
    stays = stays_between(
        session, (r.id for r in rooms), stay.check_in - margin, stay.check_out + margin
    )
    result = []
    for room in rooms:
        free = rooms_free(room.total, stays[room.id], stay)
        others = [] if free else nearest_free(room.total, stays[room.id], stay, today())
        result.append(Offer(room, free, others))
    return result


def hold_room(
    session: Session,
    workspace_id: int,
    name: str,
    stay: Stay,
    guests: int,
    skip: int | None = None,
) -> RoomType:
    """Lock the room type and make sure it has a free room for the whole stay."""
    check_dates(stay)
    rooms = room_types(session, workspace_id)
    match = next((r for r in rooms if r.name.casefold() == name.strip().casefold()), None)
    if match is None:
        names = ", ".join(r.name for r in rooms)
        raise HTTPException(status_code=422, detail=f"There is no such room. The rooms are: {names}")
    if guests > match.max_guests:
        raise HTTPException(
            status_code=422, detail=f"{match.name} sleeps {match.max_guests} at most"
        )
    room = session.scalars(
        select(RoomType)
        .where(RoomType.id == match.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()
    taken = stays_between(session, [room.id], stay.check_in, stay.check_out, skip)[room.id]
    if not rooms_free(room.total, taken, stay):
        raise HTTPException(status_code=409, detail=f"{room.name} is full on those dates")
    return room
