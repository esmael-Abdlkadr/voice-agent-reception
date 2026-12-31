"""What the receptionist can do during a call."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx
from livekit.agents import FunctionTool, function_tool

from app.backend import Backend, CallRecord

NOT_FOUND_YET = ("First find the booking with find_booking.", {"error": "no_booking"})
WRONG_YEAR_DAYS = 90
ANYTHING = ""
ASKS_TO_CANCEL = r"\b(shall|should|want|like|can|may)\b.*\bcancel"
ORDINALS = (
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth "
    "fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth thirtieth"
).split()


def next_time(day: str, today: date) -> str:
    """Correct a wrong year. Around New Year the model often says last January for the next one."""
    try:
        parsed = date.fromisoformat(day)
        while (today - parsed).days > WRONG_YEAR_DAYS:
            parsed = parsed.replace(year=parsed.year + 1)
    except ValueError:
        return day
    return parsed.isoformat()


def _dates(check_in: str, nights: int) -> dict[str, str]:
    try:
        check_out = (date.fromisoformat(check_in) + timedelta(days=nights)).isoformat()
    except (ValueError, OverflowError):
        check_out = check_in
    return {"check_in": check_in, "check_out": check_out}


def _day(value: str) -> str:
    return date.fromisoformat(value).strftime("%A, %B %-d")


def _spoken_day(iso_date: str) -> str:
    """A pattern for the day of the month as an agent writes it: 14, 14th or fourteenth."""
    try:
        day = date.fromisoformat(iso_date).day
    except ValueError:
        return ANYTHING
    if day <= 20 or day == 30:
        word = ORDINALS[min(day, 21) - 1]
    else:
        word = f"{'twenty' if day < 30 else 'thirty'}[- ]{ORDINALS[day % 10 - 1]}"
    return rf"\b({day}(st|nd|rd|th)?|{word})\b"


def _upcoming(day: str) -> str:
    return next_time(day, datetime.now(timezone.utc).date())


def _refused(response: httpx.Response) -> tuple[str, dict] | None:
    """The API explains full rooms and wrong details in plain words the model can use."""
    if response.status_code not in (409, 422):
        response.raise_for_status()
        return None
    detail = response.json()["detail"]
    if response.status_code == 409:
        return f"{detail}. Nothing was saved. Use check_rooms to offer something else.", {
            "error": "full"
        }
    reason = detail if isinstance(detail, str) else "Those details are not valid"
    return f"{reason}. Check it with the guest.", {"error": "invalid_details"}


def _describe(offer: dict[str, Any], nights: int) -> str:
    if offer["free"]:
        price = f"{offer['nightly_rate']} dollars a night, {offer['total_price']} in total before tax"
        return f"{offer['room_type']}: {offer['free']} free, {price}, sleeps {offer['max_guests']}"
    others = " or ".join(_day(option["check_in"]) for option in offer["other_dates"])
    instead = (
        f"Offer the same {nights} nights from {others}, when it is free"
        if others
        else "It has no free dates near these"
    )
    return f"{offer['room_type']}: full. {instead}"


def _booking(booking: dict[str, Any]) -> str:
    return (
        f"{booking['room_type'] or 'a room'} for {booking['guest_name']}, "
        f"{_day(booking['check_in'])} to {_day(booking['check_out'])}, "
        f"{booking['num_guests']} guests"
    )


def _brief(booking: dict[str, Any]) -> dict[str, Any]:
    return {key: booking[key] for key in ("id", "check_in", "check_out", "room_type", "status")}


def _proposal(
    action: str, check_in: str, nights: int, num_guests: int, total_price: int | None
) -> str | None:
    """The question to ask before saving, or nothing when the dates are not valid."""
    stay = _dates(check_in, nights)
    if stay["check_out"] <= stay["check_in"]:
        return None
    guests = f"{num_guests} guest{'' if num_guests == 1 else 's'}"
    price = f", at {total_price} dollars in total before tax" if total_price else ""
    dates = f"{_day(stay['check_in'])} to {_day(stay['check_out'])}"
    return f"Shall I {action}, from {dates}, for {guests}{price}?"


def _ask_first(record: CallRecord, question: str | None) -> tuple[str, dict]:
    if question:
        record.ask_next(question)
    return (
        "Nothing is saved yet. Ask one question with the full name, dates, room, number of guests "
        "and price, and wait for the guest to say yes.",
        {"error": "not_confirmed"},
    )


def build_tools(
    backend: Backend, record: CallRecord, webhooks: list[dict[str, Any]], caller_phone: str | None
) -> list[FunctionTool]:
    @function_tool
    async def search_knowledge_base(query: str) -> str:
        """Search the company's documents. Use it for every question about the company, its
        services, prices, opening hours or rules.

        Args:
            query: What to look for, in a few words.
        """

        async def search() -> tuple[str, dict]:
            response = await backend.request(
                "POST", "/knowledge/search", json={"query": query, "limit": 3}
            )
            response.raise_for_status()
            hits = response.json()["hits"]
            if not hits:
                return "Nothing was found in the documents.", {"hit_count": 0}
            passages = "\n---\n".join(hit["text"] for hit in hits)
            return passages, {"hit_count": len(hits), "files": sorted({h["filename"] for h in hits})}

        return await record.tool("search_knowledge_base", {"query": query}, search)

    @function_tool
    async def escalate_to_human(reason: str) -> str:
        """Call a person from the team to this line. Use it when the caller asks for a person,
        is upset, or needs something you cannot do.

        Args:
            reason: One short sentence that tells the team what the caller needs.
        """

        async def escalate() -> tuple[str, dict]:
            if record.escalation_reason:
                return (
                    "The team already knows, and nobody has joined yet. Do not call them again. "
                    "Say so, and help with what you can.",
                    {"team_called": True},
                )
            record.escalate(reason)
            return (
                "The team was asked to join this call, but nobody has joined yet. Tell the caller "
                "you asked the team to join, and ask for a phone number or email in case nobody can.",
                {"team_called": True},
            )

        return await record.tool("escalate_to_human", {"reason": reason}, escalate)

    @function_tool
    async def check_rooms(check_in: str, nights: int, num_guests: int) -> str:
        """See which rooms are free and what they cost. Use it as soon as you know the dates and
        the number of guests, and again when any of them changes.

        Args:
            check_in: First night, as YYYY-MM-DD.
            nights: How many nights.
            num_guests: How many people will stay.
        """
        check_in = _upcoming(check_in)
        args = {"check_in": check_in, "nights": nights, "num_guests": num_guests}

        async def check() -> tuple[str, dict]:
            response = await backend.request(
                "GET",
                "/rooms/availability",
                params={**_dates(check_in, nights), "guests": num_guests},
            )
            if problem := _refused(response):
                return problem
            offers = response.json()
            if not offers:
                return "No room is big enough for that many guests.", {"free": []}
            for offer in offers:
                if offer["free"]:
                    room = (check_in, nights, offer["room_type"])
                    record.prices[room] = offer["total_price"]
            stay = _dates(check_in, nights)
            lines = [f"{_day(stay['check_in'])} to {_day(stay['check_out'])}:"]
            lines += [_describe(offer, nights) for offer in offers]
            return "\n".join(lines), {
                "free": [offer["room_type"] for offer in offers if offer["free"]]
            }

        return await record.tool("check_rooms", args, check)

    @function_tool
    async def book_room(
        guest_name: str,
        check_in: str,
        nights: int,
        room_type: str,
        num_guests: int,
        wishes: str = "",
    ) -> str:
        """Book a free room. Use it only after you repeated all the details and the guest said
        yes.

        Args:
            guest_name: Full name for the booking.
            check_in: First night, as YYYY-MM-DD.
            nights: How many nights.
            room_type: The room the guest chose, named exactly as in check_rooms.
            num_guests: How many people will stay.
            wishes: What the guest asked for, now or on an earlier call, such as a high floor.
        """
        check_in = _upcoming(check_in)
        args = {
            "guest_name": guest_name,
            "check_in": check_in,
            "nights": nights,
            "room_type": room_type,
            "num_guests": num_guests,
            "wishes": wishes,
        }

        async def book() -> tuple[str, dict]:
            if not record.knows_guest(guest_name):
                return "The guest has not given a name yet. Ask for it.", {"error": "no_name"}
            if not record.guest_answered(
                *map(re.escape, guest_name.split()), early=_spoken_day(check_in)
            ):
                price = record.prices.get((check_in, nights, room_type))
                action = f"book the {room_type} for {guest_name}"
                return _ask_first(record, _proposal(action, check_in, nights, num_guests, price))
            response = await backend.request(
                "POST",
                "/reservations",
                json={
                    **_dates(check_in, nights),
                    "guest_name": guest_name,
                    "guest_phone": caller_phone,
                    "room_type": room_type,
                    "num_guests": num_guests,
                    "notes": wishes[:1000],
                },
            )
            if problem := _refused(response):
                return problem
            booked = response.json()
            if booked["status"] == "requested":
                return "The request is saved. The team will confirm it.", _brief(booked)
            return f"Booked and confirmed: {_booking(booked)}.", _brief(booked)

        return await record.tool("book_room", args, book)

    @function_tool
    async def find_booking(guest_name: str, check_in: str) -> str:
        """Find a booking the guest already has. It needs both the full name and the check-in
        date, so ask for the one that is missing.

        Args:
            guest_name: Full name on the booking.
            check_in: Check-in date of the booking, as YYYY-MM-DD.
        """
        check_in = _upcoming(check_in)
        args = {"guest_name": guest_name, "check_in": check_in}

        async def find() -> tuple[str, dict]:
            record.booking = None
            if not record.knows_guest(guest_name):
                return "The guest has not given that name. Ask for the full name.", {
                    "error": "no_name"
                }
            response = await backend.request("POST", "/reservations/find", json=args)
            if problem := _refused(response):
                return problem
            if (found := response.json()) is None:
                return (
                    "No booking matches that full name and check-in date. Ask the guest to check "
                    "both. Do not say if only one of them is right.",
                    {"found": False},
                )
            record.booking = found
            return f"Found: {_booking(found)}, {found['status']}.", _brief(found)

        return await record.tool("find_booking", args, find)

    @function_tool
    async def change_booking(check_in: str, nights: int, room_type: str, num_guests: int) -> str:
        """Change the booking you found with find_booking. Give all the details, the new ones and
        the ones that stay the same. Use it only after the guest agreed to the change.

        Args:
            check_in: First night, as YYYY-MM-DD.
            nights: How many nights.
            room_type: The room, named exactly as in check_rooms.
            num_guests: How many people will stay.
        """
        check_in = _upcoming(check_in)
        args = {
            "check_in": check_in,
            "nights": nights,
            "room_type": room_type,
            "num_guests": num_guests,
        }

        async def change() -> tuple[str, dict]:
            if record.booking is None:
                return NOT_FOUND_YET
            if not record.guest_answered(_spoken_day(check_in)):
                price = record.prices.get((check_in, nights, room_type))
                action = f"change your booking to the {room_type}"
                return _ask_first(record, _proposal(action, check_in, nights, num_guests, price))
            response = await backend.request(
                "PATCH",
                f"/reservations/{record.booking['id']}/stay",
                json={
                    **_dates(check_in, nights),
                    "room_type": room_type,
                    "num_guests": num_guests,
                },
            )
            if problem := _refused(response):
                return problem
            record.booking = response.json()
            return f"Changed. The booking is now {_booking(record.booking)}.", _brief(
                record.booking
            )

        return await record.tool("change_booking", args, change)

    @function_tool
    async def cancel_booking() -> str:
        """Cancel the booking you found with find_booking. First look up the cancellation rules
        in the documents, tell the guest if there is a charge, and ask if you should cancel it.
        Use this only after the guest said yes."""

        async def cancel() -> tuple[str, dict]:
            if record.booking is None:
                return NOT_FOUND_YET
            if not record.guest_answered("cancel", early=ASKS_TO_CANCEL):
                if record.looked_up("cancel"):
                    record.ask_next(f"Shall I cancel the booking: {_booking(record.booking)}?")
                return (
                    "Nothing is cancelled yet. Look up the cancellation rules, tell the guest if "
                    "there is a charge, ask if you should cancel it, and wait for a yes.",
                    {"error": "not_confirmed"},
                )
            response = await backend.request(
                "POST", f"/reservations/{record.booking['id']}/cancel"
            )
            if problem := _refused(response):
                return problem
            cancelled, record.booking = response.json(), None
            return "The booking is cancelled.", _brief(cancelled)

        return await record.tool("cancel_booking", {}, cancel)

    return [
        search_knowledge_base,
        escalate_to_human,
        check_rooms,
        book_room,
        find_booking,
        change_booking,
        cancel_booking,
        *(_webhook_tool(webhook, record) for webhook in webhooks),
    ]


def _webhook_tool(config: dict[str, Any], record: CallRecord) -> FunctionTool:
    headers = {"Authorization": config["auth_header"]} if config.get("auth_header") else {}

    @function_tool(name=config["name"], description=config["description"])
    async def call_webhook(query: str) -> str:
        async def call() -> tuple[str, dict]:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    config["webhook_url"], json={"query": query}, headers=headers
                )
            response.raise_for_status()
            return response.text[:2000], {
                "status_code": response.status_code,
                "body_preview": response.text[:200],
            }

        return await record.tool(config["name"], {"query": query}, call)

    return call_webhook
