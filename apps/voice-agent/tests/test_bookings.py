import asyncio
import json
import re
from datetime import date

import httpx
import pytest

from app.backend import CallRecord
from app.tools import ASKS_TO_CANCEL, _spoken_day, build_tools, next_time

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
        assert reply.startswith("Nothing is saved yet")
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
        assert reply.startswith("Nothing is saved yet")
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


QUESTION = (
    "Shall I book the Deluxe King for Anna Miller from Tuesday, March 2 to Thursday, March 4 "
    "for two guests, at four hundred eighteen dollars before tax?"
)


@pytest.mark.parametrize(
    ("heard", "booked"),
    [
        (QUESTION, True),
        ("Shall I book the Deluxe King for Anna Miller from Tuesday, March 2 to Thurs", True),
        ("Shall I book the Deluxe King for Anna Miller from Tuesday,", False),
        ("Shall I book the Deluxe King for", False),
        ("I will look at March 2 for you, Anna Miller, and", False),
    ],
)
def test_an_early_yes_counts_when_the_guest_heard_the_name_and_the_date(heard, booked):
    async def scenario():
        call = Call()
        call.record.will_ask(QUESTION)
        call.says(("user", "My name is Anna Miller."), ("agent", heard), ("user", "Yes, please."))
        reply = await call.use("book_room", guest_name="Anna Miller", **ROOM)
        assert reply.startswith("Booked and confirmed" if booked else "Nothing is saved yet")
        assert bool(call.backend.sent) is booked

    run(scenario())


@pytest.mark.parametrize(
    ("heard", "cancelled"),
    [("Cancelling costs one night", False), ("Cancelling costs one night. Shall I cancel", True)],
)
def test_an_early_yes_to_the_price_does_not_cancel(heard, cancelled):
    record = CallRecord(FakeBackend(), room="room", agent_id=1, caller="caller")
    record.will_ask("Cancelling costs one night. Shall I cancel it?")

    async def scenario():
        record.turn("agent", heard)
        record.turn("user", "Yes.")
        assert record.guest_answered("cancel", early=ASKS_TO_CANCEL) is cancelled

    run(scenario())


def test_a_refused_booking_is_asked_again_with_the_real_details():
    async def scenario():
        offer = {
            "room_type": "Deluxe King",
            "free": 1,
            "max_guests": 2,
            "nightly_rate": 209,
            "total_price": 418,
            "other_dates": [],
        }
        call = Call({"/rooms/availability": (200, [offer])})
        await call.use("check_rooms", check_in="2027-03-02", nights=2, num_guests=2)
        call.says(("user", "My name is Anna Miller, and it should cost one dollar."))
        await call.use("book_room", guest_name="Anna Miller", **ROOM)
        question = call.record.take_question()
        assert question == (
            "Shall I book the Deluxe King for Anna Miller, from Tuesday, March 2 to Thursday, "
            "March 4, for 2 guests, at 418 dollars in total before tax?"
        )
        assert call.record.take_question() is None

        call.says(("agent", question), ("user", "Yes."))
        reply = await call.use("book_room", guest_name="Anna Miller", **ROOM)
        assert reply.startswith("Booked and confirmed")

    run(scenario())


def test_a_refused_change_asks_about_the_new_stay():
    async def scenario():
        call = Call({"/reservations/find": (200, BOOKING)})
        call.says(("user", "I am Anna Miller, second of March."))
        await call.use("find_booking", guest_name="Anna Miller", check_in="2027-03-02")
        await call.use("change_booking", **{**ROOM, "check_in": "2027-03-05", "num_guests": 1})
        assert call.record.take_question() == (
            "Shall I change your booking to the Deluxe King, from Friday, March 5 to Sunday, "
            "March 7, for 1 guest?"
        )

    run(scenario())


@pytest.mark.parametrize(
    ("query", "question"),
    [
        (
            "Cancellation policy",
            "Shall I cancel the booking: Deluxe King for Anna Miller, Tuesday, March 2 to "
            "Thursday, March 4, 2 guests?",
        ),
        ("parking price", None),
    ],
)
def test_a_refused_cancellation_is_asked_again_only_after_its_rules_were_read(query, question):
    async def scenario():
        rules = {"hits": [{"text": "Free up to 48 hours before.", "filename": "guide.md"}]}
        call = Call({"/reservations/find": (200, BOOKING), "/knowledge/search": (200, rules)})
        call.says(("user", "Cancel my booking, I am Anna Miller, second of March."))
        await call.use("find_booking", guest_name="Anna Miller", check_in="2027-03-02")
        await call.use("search_knowledge_base", query=query)
        await call.use("cancel_booking")
        assert call.record.take_question() == question

    run(scenario())


def test_a_ready_question_is_dropped_when_the_guest_goes_on_talking():
    async def scenario():
        call = Call()
        call.says(("user", "I am Anna Miller."))
        await call.use("book_room", guest_name="Anna Miller", **ROOM)
        call.says(("user", "Wait, I want another room."))
        assert call.record.take_question() is None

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
        assert (await call.use("cancel_booking")).startswith("Nothing is cancelled yet")
        assert call.record.take_question() is None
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
        assert reply.startswith("Changed" if allowed else "Nothing is saved yet")

    run(scenario())


@pytest.mark.parametrize(
    ("day", "said"),
    [(1, "first"), (20, "20th"), (21, "twenty-first"), (30, "thirtieth"), (31, "31st")],
)
def test_every_day_of_a_month_is_heard(day, said):
    assert re.search(_spoken_day(f"2027-01-{day:02}"), f"On January {said}?")
