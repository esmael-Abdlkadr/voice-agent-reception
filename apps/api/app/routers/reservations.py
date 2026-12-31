"""Bookings, made by the voice agent during a call or managed by the team.

A workspace with room types gets real bookings: the room is checked and held.
A workspace without them only collects requests for the team to confirm.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Reservation, User, Workspace
from app.schemas import (
    ReservationCreate,
    ReservationFind,
    ReservationPublic,
    ReservationStay,
    ReservationUpdate,
)
from app.services import auth_service, booking, events

router = APIRouter(prefix="/workspaces/{workspace_id}/reservations", tags=["reservations"])


def _save(session: Session, reservation: Reservation) -> ReservationPublic:
    session.flush()
    saved = ReservationPublic.model_validate(reservation)
    events.publish_reservation(session, reservation, saved.model_dump(mode="json"))
    session.commit()
    return saved


def _bookable(
    reservation_id: int,
    workspace: Workspace = Depends(auth_service.require_workspace_role("viewer")),
    caller: User | None = Depends(auth_service.optional_user),
    session: Session = Depends(get_session),
) -> Reservation:
    """A booking this caller may change: the worker and managers any, a member only their own."""
    reservation = session.get(Reservation, reservation_id, with_for_update=True)
    if (
        reservation is None
        or reservation.workspace_id != workspace.id
        or not (
            caller is None
            or reservation.owner_user_id == caller.id
            or auth_service.is_workspace_manager(session, caller, workspace.id)
        )
    ):
        raise HTTPException(status_code=404, detail="Reservation not found")
    return reservation


@router.post("/find", response_model=ReservationPublic | None)
def find_reservation(
    payload: ReservationFind,
    workspace: Workspace = Depends(auth_service.require_workspace_role("viewer")),
    caller: User | None = Depends(auth_service.optional_user),
    session: Session = Depends(get_session),
) -> ReservationPublic | None:
    """Find one booking by full name and check-in date. Both must match, so a caller
    who only knows a name learns nothing."""
    statement = select(Reservation).where(
        Reservation.workspace_id == workspace.id,
        Reservation.check_in == payload.check_in,
        Reservation.status.in_(booking.HOLDING),
    )
    if caller and not auth_service.is_workspace_manager(session, caller, workspace.id):
        statement = statement.where(Reservation.owner_user_id == caller.id)
    matches = [
        r
        for r in session.scalars(statement.order_by(Reservation.id))
        if booking.same_guest(payload.guest_name, r.guest_name)
    ]
    return ReservationPublic.model_validate(matches[0]) if matches else None


@router.get("", response_model=list[ReservationPublic])
def list_reservations(
    workspace: Workspace = Depends(auth_service.require_workspace_role("viewer")),
    viewer: User = Depends(auth_service.current_user),
    session: Session = Depends(get_session),
    upcoming_only: bool = Query(default=False),
) -> list[ReservationPublic]:
    stmt = select(Reservation).where(Reservation.workspace_id == workspace.id)
    if not auth_service.is_workspace_manager(session, viewer, workspace.id):
        stmt = stmt.where(Reservation.owner_user_id == viewer.id)
    if upcoming_only:
        stmt = stmt.where(Reservation.check_in >= datetime.now(timezone.utc).date())
    stmt = stmt.order_by(Reservation.check_in, Reservation.id).limit(500)
    return [ReservationPublic.model_validate(r) for r in session.scalars(stmt)]


@router.post("", response_model=ReservationPublic, status_code=status.HTTP_201_CREATED)
def create_reservation(
    payload: ReservationCreate,
    workspace: Workspace = Depends(auth_service.require_workspace_role("viewer")),
    caller: User | None = Depends(auth_service.optional_user),
    session: Session = Depends(get_session),
) -> ReservationPublic:
    stay = booking.Stay(payload.check_in, payload.check_out)
    booking.check_dates(stay)
    reservation = Reservation(
        **payload.model_dump(),
        workspace_id=workspace.id,
        owner_user_id=caller.id if caller else None,
        status="requested",
    )
    if booking.room_types(session, workspace.id):
        room = booking.hold_room(
            session, workspace.id, payload.room_type, stay, payload.num_guests
        )
        reservation.room_type_id = room.id
        reservation.room_type = room.name
        reservation.status = "confirmed"
    session.add(reservation)
    return _save(session, reservation)


@router.patch("/{reservation_id}/stay", response_model=ReservationPublic)
def change_stay(
    payload: ReservationStay,
    reservation: Reservation = Depends(_bookable),
    session: Session = Depends(get_session),
) -> ReservationPublic:
    """Move a booking to other dates or another room. If the new room is full, nothing changes."""
    if reservation.status not in booking.HOLDING:
        raise HTTPException(status_code=409, detail="This booking is cancelled")
    stay = booking.Stay(payload.check_in, payload.check_out)
    booking.check_dates(stay)
    if booking.room_types(session, reservation.workspace_id):
        room = booking.hold_room(
            session,
            reservation.workspace_id,
            payload.room_type,
            stay,
            payload.num_guests,
            skip=reservation.id,
        )
        reservation.room_type_id = room.id
        reservation.room_type = room.name
    else:
        reservation.room_type = payload.room_type
    reservation.check_in = stay.check_in
    reservation.check_out = stay.check_out
    reservation.num_guests = payload.num_guests
    return _save(session, reservation)


@router.post("/{reservation_id}/cancel", response_model=ReservationPublic)
def cancel_reservation(
    reservation: Reservation = Depends(_bookable), session: Session = Depends(get_session)
) -> ReservationPublic:
    reservation.status = "cancelled"
    return _save(session, reservation)


@router.patch(
    "/{reservation_id}",
    response_model=ReservationPublic,
    dependencies=[Depends(auth_service.require_workspace_role("admin"))],
)
def update_reservation(
    payload: ReservationUpdate,
    reservation: Reservation = Depends(_bookable),
    session: Session = Depends(get_session),
) -> ReservationPublic:
    """Confirm or cancel from the dashboard. A cancelled booking gave its room back, so it
    can only return through a new booking."""
    if payload.status is not None and payload.status != reservation.status:
        if reservation.status == "cancelled":
            raise HTTPException(status_code=409, detail="This booking is cancelled")
        reservation.status = payload.status
    return _save(session, reservation)
