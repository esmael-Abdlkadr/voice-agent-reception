import asyncio
import json
import re
from datetime import date

import httpx
import pytest

from app.backend import CallRecord
from app.tools import _spoken_day, build_tools, next_time

BOOKING = {
    "id": 7,
    "guest_name": "Anna Miller",
    "check_in": "2027-03-02",
    "check_out": "2027-03-04",
    "room_type": "Deluxe King",
    "num_guests": 2,
    "status": "confirmed",
}
ROOM = {"check_in": "2027-03-02", "nights": 2, "room_type": "Deluxe King", "num_guests": 2}


class FakeBackend:
    """Answers with the given replies by path, and keeps what was sent."""

    def __init__(self, replies=None):
        self.replies = {"/reservations": (201, BOOKING), **(replies or {})}
        self.sent = []

    async def request(self, method, path, **kwargs):
        if path == "/calls/stream":
            return httpx.Response(202, request=httpx.Request(method, "http://test"))
        self.sent.append((method, path, kwargs.get("json") or kwargs.get("params")))
        status, body = self.replies[path]
        return httpx.Response(
            status, content=json.dumps(body), request=httpx.Request(method, "http://test")
        )


class Call:
    def __init__(self, replies=None):
        self.backend = FakeBackend(replies)
        self.record = CallRecord(self.backend, room="room", agent_id=1, caller="caller")
        self.tools = {t.info.name: t for t in build_tools(self.backend, self.record, [], None)}

    def says(self, *turns):
        for role, text in turns:
            self.record.turn(role, text)

    async def use(self, name, **args):
        return await self.tools[name](**args)


def run(scenario):
    return asyncio.run(scenario)


def test_nothing_is_booked_before_the_guest_gives_a_name():
    async def scenario():
        call = Call()
        call.says(("user", "I need a room for two nights."))
        assert "name" in await call.use("book_room", guest_name="Anna Miller", **ROOM)
        assert call.backend.sent == []

    run(scenario())


def test_nothing_is_booked_before_the_details_are_repeated():
    async def scenario():
        call = Call()
        call.says(("user", "My name is Anna Miller."))
        reply = await call.use("book_room", guest_name="Anna Miller", **ROOM)
        assert reply.startswith("Not booked yet")
        assert call.backend.sent == []

    run(scenario())


def test_a_first_name_in_the_question_is_not_enough():
    async def scenario():
        call = Call()
        call.says(
            ("user", "My name is Anna Miller."),
            ("agent", "Shall I book the Deluxe King for you, Anna?"),
            ("user", "Yes."),
        )
        reply = await call.use("book_room", guest_name="Anna Miller", **ROOM)
        assert reply.startswith("Not booked yet")
        assert call.backend.sent == []

    run(scenario())


def confirmed_call(replies=None):
    call = Call(replies)
    call.says(
        ("user", "My name is Anna Miller."),
        ("agent", "Deluxe King for Anna Miller, two guests, second to fourth of March. Correct?"),
        ("user", "Yes."),
    )
    return call


def test_a_confirmed_booking_is_saved_once():
    async def scenario():
        call = confirmed_call()
        reply = await call.use("book_room", guest_name="Anna Miller", **ROOM)
        assert reply.startswith("Booked and confirmed: Deluxe King for Anna Miller, Tuesday, March 2")
        [(_, _, saved)] = call.backend.sent
        assert (saved["check_in"], saved["check_out"]) == ("2027-03-02", "2027-03-04")

    run(scenario())


def test_the_agent_hears_that_the_room_is_full():
    async def scenario():
        full = {"/reservations": (409, {"detail": "Deluxe King is full on those dates"})}
        reply = await confirmed_call(full).use("book_room", guest_name="Anna Miller", **ROOM)
        assert reply.startswith("Deluxe King is full on those dates. Nothing was saved.")

    run(scenario())


def test_a_date_that_does_not_exist_is_checked_with_the_guest():
    async def scenario():
        wrong = {"/reservations": (422, {"detail": [{"msg": "Input should be a valid date"}]})}
        call = confirmed_call(wrong)
        reply = await call.use(
            "book_room", guest_name="Anna Miller", **{**ROOM, "check_in": "2027-02-30"}
        )
        assert reply == "Those details are not valid. Check it with the guest."

    run(scenario())


def test_free_rooms_come_with_prices_and_full_ones_with_other_dates():
    async def scenario():
        offers = [
            {
                "room_type": "Standard Queen",
                "free": 2,
                "max_guests": 2,
                "nightly_rate": 149,
                "total_price": 298,
                "other_dates": [],
            },
            {
                "room_type": "Deluxe King",
                "free": 0,
                "max_guests": 2,
                "nightly_rate": 209,
                "total_price": 418,
                "other_dates": [{"check_in": "2027-03-04", "check_out": "2027-03-06"}],
            },
        ]
        call = Call({"/rooms/availability": (200, offers)})
        reply = await call.use("check_rooms", check_in="2027-03-02", nights=2, num_guests=2)
        assert reply.splitlines() == [
            "Tuesday, March 2 to Thursday, March 4:",
            "Standard Queen: 2 free, 149 dollars a night, 298 in total before tax, sleeps 2",
            "Deluxe King: full. Offer the same 2 nights from Thursday, March 4, when it is free",
        ]

    run(scenario())


@pytest.mark.parametrize(("tool", "args"), [("change_booking", ROOM), ("cancel_booking", {})])
def test_a_booking_must_be_found_before_it_is_touched(tool, args):
    async def scenario():
        call = Call()
        call.says(("agent", "Should I cancel it?"), ("user", "Yes."))
        assert (await call.use(tool, **args)).startswith("First find the booking")
        assert call.backend.sent == []

    run(scenario())


def test_a_booking_is_cancelled_only_after_a_clear_question():
    async def scenario():
        call = Call(
            {
                "/reservations/find": (200, BOOKING),
                "/reservations/7/cancel": (200, {**BOOKING, "status": "cancelled"}),
            }
        )
        call.says(("user", "Cancel my booking, I am Anna Miller, second of March."))
        found = await call.use("find_booking", guest_name="Anna Miller", check_in="2027-03-02")
        assert found.startswith("Found: Deluxe King for Anna Miller")
        assert (await call.use("cancel_booking")).startswith("Not cancelled yet")
        call.says(("agent", "It is free of charge. Should I cancel it?"), ("user", "Yes please."))
        assert await call.use("cancel_booking") == "The booking is cancelled."
        assert [path for _, path, _ in call.backend.sent] == [
            "/reservations/find",
            "/reservations/7/cancel",
        ]

    run(scenario())


def test_a_wrong_name_or_date_tells_the_caller_nothing():
    async def scenario():
        call = Call({"/reservations/find": (200, None)})
        call.says(("user", "I am Anna Miller, my booking is on the third."))
        reply = await call.use("find_booking", guest_name="Anna Miller", check_in="2027-03-03")
        assert reply.startswith("No booking matches")
        assert call.record.booking is None

    run(scenario())


def test_an_answer_in_two_parts_still_counts():
    async def scenario():
        record = Call().record
        for role, text in (("agent", "Should I cancel it?"), ("user", "Yes."), ("user", "Please.")):
            record.turn(role, text)
        assert record.guest_answered("cancel")
        assert not record.guest_answered("change")

    run(scenario())


@pytest.mark.parametrize(
    ("heard", "meant"),
    [
        ("2026-01-09", "2027-01-09"),
        ("2025-01-09", "2027-01-09"),
        ("2027-01-09", "2027-01-09"),
        ("2026-12-30", "2026-12-30"),
        ("next friday", "next friday"),
    ],
)
def test_a_wrong_year_becomes_the_next_one(heard, meant):
    assert next_time(heard, date(2026, 12, 31)) == meant


def test_the_team_is_called_only_once():
    async def scenario():
        call = Call()
        first = await call.use("escalate_to_human", reason="Wants the manager")
        second = await call.use("escalate_to_human", reason="Still wants the manager")
        assert first.startswith("The team was asked")
        assert second.startswith("The team already knows")
        assert call.record.escalation_reason == "Wants the manager"

    run(scenario())


@pytest.mark.parametrize(
    ("question", "allowed"),
    [
        ("Your booking starts on March 2. What new dates would you like?", False),
        ("Shall I move it to Friday, March 5, for two nights?", True),
        ("Shall I move it to March 5th?", True),
        ("Shall I move it to March fifth?", True),
        ("Shall I move it to March 15?", False),
        ("Shall I move it to March fifteenth?", False),
        ("I will move it to March 5.", False),
    ],
)
def test_a_change_needs_a_question_with_the_new_date(question, allowed):
    async def scenario():
        moved = {**BOOKING, "check_in": "2027-03-05", "check_out": "2027-03-07"}
        call = Call(
            {"/reservations/find": (200, BOOKING), "/reservations/7/stay": (200, moved)}
        )
        call.says(("user", "I am Anna Miller, second of March."))
        await call.use("find_booking", guest_name="Anna Miller", check_in="2027-03-02")
        call.says(("agent", question), ("user", "Yes, March fifth."))
        reply = await call.use("change_booking", **{**ROOM, "check_in": "2027-03-05"})
        assert reply.startswith("Changed" if allowed else "Not changed yet")

    run(scenario())


@pytest.mark.parametrize(
    ("day", "said"),
    [(1, "first"), (20, "20th"), (21, "twenty-first"), (30, "thirtieth"), (31, "31st")],
)
def test_every_day_of_a_month_is_heard(day, said):
    assert re.search(_spoken_day(f"2027-01-{day:02}"), f"On January {said}?")
