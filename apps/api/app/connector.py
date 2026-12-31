"""The hotel as a connector for chat apps, over the Model Context Protocol.

The tools call the same functions as the voice agent, so the same rules hold: a room is
locked while it is booked, and a booking is only found by full name and check-in date.
A booking also needs the exact price that the guest agreed to.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from mcp.server.apps import Apps
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionFactory
from app.models import Reservation, User, Workspace
from app.routers import knowledge, reservations, rooms
from app.schemas import (
    KnowledgeSearchRequest,
    ReservationCreate,
    ReservationFind,
    ReservationPublic,
    ReservationStay,
    RoomOffer,
)
from app.services import auth_service, booking, connector_auth, demo

CARD = "ui://hotel/card.html"
CHAT_ORIGINS = ["https://claude.ai", "https://chatgpt.com"]
INSTRUCTIONS = """You are helping a guest with a demo hotel. The hotel and its prices are made up.
Look for free rooms before you talk about prices. Before you book, change or cancel anything,
repeat the full name, the dates, the room and the total price, and wait for a clear yes.
Never guess a name or a date. If you do not have it, ask."""

GuestName = Annotated[
    str, Field(min_length=1, max_length=255, description="First and last name of the guest")
]
CheckIn = Annotated[date, Field(description="First night, as YYYY-MM-DD")]
CheckOut = Annotated[date, Field(description="Day the guest leaves, as YYYY-MM-DD")]
BookedCheckIn = Annotated[
    date, Field(description="Check-in date the guest gives for the booking, as YYYY-MM-DD")
]
RoomName = Annotated[
    str, Field(min_length=1, max_length=128, description="Room name, exactly as find_rooms gives it")
]
Guests = Annotated[int, Field(ge=1, le=20, description="Number of people")]
AgreedTotal = Annotated[
    int, Field(ge=0, description="Total price in dollars that the guest said yes to")
]


class FreeRooms(BaseModel):
    hotel: str
    check_in: date
    check_out: date
    nights: int
    guests: int
    rooms: list[RoomOffer]


class Booking(BaseModel):
    hotel: str
    status: str
    guest_name: str
    room_type: str
    check_in: date
    check_out: date
    nights: int
    guests: int
    total_price: int | None
    note: str = ""


class HotelAnswer(BaseModel):
    passages: list[str]


@dataclass(frozen=True)
class Visit:
    session: Session
    user: User
    workspace: Workspace

    def total(self, room_type: str, stay: booking.Stay) -> int | None:
        name = room_type.strip().casefold()
        found = booking.room_types(self.session, self.workspace.id)
        rate = next((r.nightly_rate for r in found if r.name.casefold() == name), None)
        return None if rate is None else rate * stay.nights

    def check_total(self, room_type: str, stay: booking.Stay, agreed: int) -> None:
        booking.check_dates(stay)
        total = self.total(room_type, stay)
        if total is not None and total != agreed:
            raise ToolError(
                f"Nothing was saved. {room_type} costs ${total} for these dates, not ${agreed}. "
                "Tell the guest the right price and ask again."
            )

    def find(self, guest_name: str, check_in: date) -> ReservationPublic:
        found = reservations.find_reservation(
            ReservationFind(guest_name=guest_name, check_in=check_in),
            self.workspace,
            self.user,
            self.session,
        )
        if found is None:
            raise ToolError("There is no booking with this full name and check-in date.")
        return found

    def locked(self, reservation_id: int) -> Reservation:
        return self.session.get_one(Reservation, reservation_id, with_for_update=True)

    def same_booking(
        self, guest_name: str, room_type: str, stay: booking.Stay
    ) -> Reservation | None:
        """The booking a repeated request already made. Requests of one hotel wait for each other."""
        self.session.get_one(Workspace, self.workspace.id, with_for_update={"key_share": True})
        return self.session.scalars(
            select(Reservation).where(
                Reservation.workspace_id == self.workspace.id,
                Reservation.status.in_(booking.HOLDING),
                Reservation.check_in == stay.check_in,
                Reservation.check_out == stay.check_out,
                func.lower(Reservation.guest_name) == guest_name.strip().lower(),
                func.lower(Reservation.room_type) == room_type.strip().lower(),
            )
        ).first()

    def slip(self, saved: ReservationPublic, note: str = "") -> Booking:
        stay = booking.Stay(saved.check_in, saved.check_out)
        return Booking(
            hotel=self.workspace.name,
            status=saved.status,
            guest_name=saved.guest_name,
            room_type=saved.room_type,
            check_in=saved.check_in,
            check_out=saved.check_out,
            nights=stay.nights,
            guests=saved.num_guests,
            total_price=self.total(saved.room_type, stay),
            note=note,
        )


@contextmanager
def visit() -> Iterator[Visit]:
    token = get_access_token()
    with SessionFactory() as session:
        try:
            user = session.get(User, int(token.subject))
            if user is None:
                raise ToolError("This connection has ended. Please connect the hotel again.")
            workspace, _ = auth_service.resolve_member_role(
                session, user, token.claims["workspace_id"]
            )
            demo.limit_connector(session, user)
            yield Visit(session, user, workspace)
        except HTTPException as error:
            raise ToolError(str(error.detail)) from error


def _reads(title: str) -> ToolAnnotations:
    return ToolAnnotations(title=title, read_only_hint=True, open_world_hint=False)


def _writes(title: str, destructive: bool = True) -> ToolAnnotations:
    return ToolAnnotations(
        title=title,
        read_only_hint=False,
        destructive_hint=destructive,
        idempotent_hint=not destructive,
        open_world_hint=False,
    )


apps = Apps()
apps.add_html_resource(
    CARD,
    (Path(__file__).parent / "connector_card.html").read_text(),
    name="Hotel card",
    prefers_border=False,
)


@apps.tool(resource_uri=CARD, title="Find free rooms", annotations=_reads("Find free rooms"))
def find_rooms(check_in: CheckIn, check_out: CheckOut, guests: Guests = 1) -> FreeRooms:
    """Show every room that fits the guests, with the price and how many are free.
    A full room comes with the nearest free dates."""
    with visit() as v:
        return FreeRooms(
            hotel=v.workspace.name,
            check_in=check_in,
            check_out=check_out,
            nights=(check_out - check_in).days,
            guests=guests,
            rooms=rooms.availability(check_in, check_out, guests, v.workspace, v.session),
        )


@apps.tool(resource_uri=CARD, title="Book a room", annotations=_writes("Book a room", destructive=False))
def book_room(
    guest_name: GuestName,
    room_type: RoomName,
    check_in: CheckIn,
    check_out: CheckOut,
    agreed_total: AgreedTotal,
    guests: Guests = 1,
) -> Booking:
    """Book a room. Only use this after the guest heard the full name, the dates, the room and
    the total price, and said yes. It refuses a price that is not the real one."""
    stay = booking.Stay(check_in, check_out)
    with visit() as v:
        v.check_total(room_type, stay, agreed_total)
        made = v.same_booking(guest_name, room_type, stay)
        if made is not None:
            return v.slip(
                ReservationPublic.model_validate(made),
                "This booking was already there, so no second room was booked.",
            )
        saved = reservations.create_reservation(
            ReservationCreate(
                guest_name=guest_name.strip(),
                check_in=check_in,
                check_out=check_out,
                room_type=room_type,
                num_guests=guests,
            ),
            v.workspace,
            v.user,
            v.session,
        )
        return v.slip(saved)


@apps.tool(resource_uri=CARD, title="Find a booking", annotations=_reads("Find a booking"))
def find_booking(guest_name: GuestName, check_in: BookedCheckIn) -> Booking:
    """Find one booking. It needs the full name and the check-in date, and both must match.
    If nothing is found, do not guess which one was wrong."""
    with visit() as v:
        return v.slip(v.find(guest_name, check_in))


@apps.tool(resource_uri=CARD, title="Change a booking", annotations=_writes("Change a booking"))
def change_booking(
    guest_name: GuestName,
    check_in: BookedCheckIn,
    new_check_in: CheckIn,
    new_check_out: CheckOut,
    room_type: RoomName,
    guests: Guests,
    agreed_total: AgreedTotal,
) -> Booking:
    """Move a booking to other dates or another room, after the guest heard the new total price
    and said yes. If the new room is full, the old booking stays as it was."""
    with visit() as v:
        found = v.find(guest_name, check_in)
        v.check_total(room_type, booking.Stay(new_check_in, new_check_out), agreed_total)
        return v.slip(
            reservations.change_stay(
                ReservationStay(
                    check_in=new_check_in,
                    check_out=new_check_out,
                    room_type=room_type,
                    num_guests=guests,
                ),
                v.locked(found.id),
                v.session,
            )
        )


@apps.tool(resource_uri=CARD, title="Cancel a booking", annotations=_writes("Cancel a booking"))
def cancel_booking(guest_name: GuestName, check_in: BookedCheckIn) -> Booking:
    """Cancel one booking for good, after the guest said yes to cancelling it."""
    with visit() as v:
        found = v.find(guest_name, check_in)
        return v.slip(reservations.cancel_reservation(v.locked(found.id), v.session))


issuer = settings.api_public_url
server = MCPServer(
    "hotel-front-desk",
    title="Maya's front desk",
    description="Find and book rooms in a made-up hotel.",
    instructions=INSTRUCTIONS,
    website_url=settings.web_origins[0] if settings.web_origins else None,
    version="1.0.0",
    extensions=[apps],
    log_level=None,
    subscriptions=False,
    auth_server_provider=connector_auth.ConnectorAuth(),
    auth=AuthSettings(
        issuer_url=issuer,
        resource_server_url=connector_auth.RESOURCE,
        required_scopes=[connector_auth.SCOPE],
        validate_token_resource=True,
        client_registration_options=ClientRegistrationOptions(
            enabled=True,
            valid_scopes=[connector_auth.SCOPE],
            default_scopes=[connector_auth.SCOPE],
        ),
    ),
)


@server.tool(title="Ask about the hotel", annotations=_reads("Ask about the hotel"))
def ask_hotel(
    question: Annotated[str, Field(min_length=1, max_length=300, description="One short question")],
) -> HotelAnswer:
    """Search the hotel's own documents, for example about parking, breakfast or pets. Answer only
    from the passages. If they do not have the answer, say that you do not know."""
    with visit() as v:
        try:
            found = knowledge.search_kb(
                KnowledgeSearchRequest(query=question, limit=3), v.workspace, v.user, v.session
            )
        except (httpx.HTTPError, RuntimeError) as error:
            raise ToolError("The hotel documents cannot be searched right now.") from error
        return HotelAnswer(passages=[hit.text for hit in found.hits])


connector_app = server.streamable_http_app(
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(
        allowed_hosts=[urlsplit(issuer).netloc],
        allowed_origins=[*settings.web_origins, *CHAT_ORIGINS],
    ),
)
