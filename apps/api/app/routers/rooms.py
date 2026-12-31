"""Room types of a hotel, what is free, and the board that shows it."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Reservation, RoomType, Workspace
from app.schemas import BoardRow, RoomBoard, RoomOffer, RoomTypeInput, RoomTypePublic, StayDates
from app.services import auth_service, booking

router = APIRouter(prefix="/workspaces/{workspace_id}/rooms", tags=["rooms"])

BOARD_DAYS = 14


@router.get("/availability", response_model=list[RoomOffer])
def availability(
    check_in: date,
    check_out: date,
    guests: int = Query(default=1, ge=1, le=20),
    workspace: Workspace = Depends(auth_service.require_workspace_role("viewer")),
    session: Session = Depends(get_session),
) -> list[RoomOffer]:
    stay = booking.Stay(check_in, check_out)
    return [
        RoomOffer(
            room_type=offer.room.name,
            free=offer.free,
            max_guests=offer.room.max_guests,
            nightly_rate=offer.room.nightly_rate,
            total_price=offer.room.nightly_rate * stay.nights,
            other_dates=[
                StayDates(check_in=s.check_in, check_out=s.check_out) for s in offer.other_dates
            ],
        )
        for offer in booking.offers(session, workspace.id, stay, guests)
    ]


@router.get("/board", response_model=RoomBoard)
def board(
    start: date | None = None,
    workspace: Workspace = Depends(auth_service.require_workspace_role("viewer")),
    session: Session = Depends(get_session),
) -> RoomBoard:
    first = start or booking.today()
    days = [first + timedelta(days=n) for n in range(BOARD_DAYS)]
    rooms = booking.room_types(session, workspace.id)
    stays = booking.stays_between(
        session, (r.id for r in rooms), first, first + timedelta(days=BOARD_DAYS)
    )
    return RoomBoard(
        days=days,
        rooms=[
            BoardRow(
                **RoomTypePublic.model_validate(room).model_dump(),
                free=[
                    booking.rooms_free(
                        room.total, stays[room.id], booking.Stay(day, day + timedelta(days=1))
                    )
                    for day in days
                ],
            )
            for room in rooms
        ],
    )


@router.put("", response_model=list[RoomTypePublic])
def save_rooms(
    payload: list[RoomTypeInput],
    workspace: Workspace = Depends(auth_service.require_workspace_role("admin")),
    session: Session = Depends(get_session),
) -> list[RoomTypePublic]:
    """Replace the whole list. A room type with bookings ahead cannot be removed."""
    if len(payload) > 20:
        raise HTTPException(status_code=422, detail="A hotel can have up to 20 room types here")
    if len({room.name.strip().casefold() for room in payload}) != len(payload):
        raise HTTPException(status_code=422, detail="Each room type needs its own name")

    current = {room.id: room for room in booking.room_types(session, workspace.id)}
    kept = {room.id for room in payload if room.id is not None}
    if not kept <= current.keys():
        raise HTTPException(status_code=404, detail="Room type not found")

    for room_id in current.keys() - kept:
        booked = session.scalar(
            select(Reservation.id)
            .where(
                Reservation.room_type_id == room_id,
                Reservation.status.in_(booking.HOLDING),
                Reservation.check_out > booking.today(),
            )
            .limit(1)
        )
        if booked is not None:
            raise HTTPException(
                status_code=409, detail=f"{current[room_id].name} still has bookings"
            )
        session.delete(current[room_id])
    session.flush()

    for item in payload:
        room = current.get(item.id) if item.id is not None else None
        if room is None:
            room = RoomType(workspace_id=workspace.id)
            session.add(room)
        room.name = item.name.strip()
        room.total = item.total
        room.max_guests = item.max_guests
        room.nightly_rate = item.nightly_rate
    session.commit()
    return [RoomTypePublic.model_validate(r) for r in booking.room_types(session, workspace.id)]
