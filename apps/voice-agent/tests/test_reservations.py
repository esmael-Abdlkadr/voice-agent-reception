import asyncio

import httpx

from app.backend import CallRecord
from app.tools import build_tools


class FakeBackend:
    def __init__(self):
        self.saved = []

    async def request(self, method, path, **kwargs):
        if path == "/reservations":
            self.saved.append(kwargs["json"])
        return httpx.Response(200, json={"id": 7}, request=httpx.Request(method, "http://test"))


def book(*turns):
    backend = FakeBackend()

    async def run():
        record = CallRecord(backend, room="room", agent_id=1, caller="caller")
        for role, text in turns:
            record.turn(role, text)
        tools = {tool.info.name: tool for tool in build_tools(backend, record, [], None)}
        return await tools["create_reservation"](
            guest_name="Anna Miller",
            check_in="2027-03-02",
            check_out="2027-03-04",
            room_type="Deluxe King",
            num_guests=2,
        )

    return asyncio.run(run()), backend.saved


def test_nothing_is_saved_before_the_guest_gives_a_name():
    reply, saved = book(("user", "I need a room for two nights."))
    assert "name" in reply
    assert saved == []


def test_nothing_is_saved_before_the_details_are_repeated():
    reply, saved = book(("user", "My name is Anna Miller."))
    assert reply.startswith("Not saved yet")
    assert saved == []


def test_a_confirmed_booking_is_saved_once():
    reply, saved = book(
        ("user", "My name is Anna Miller."),
        ("agent", "Deluxe King for Anna Miller, two guests, second to fourth of March. Correct?"),
        ("user", "Yes."),
    )
    assert reply.startswith("Saved")
    assert [booking["guest_name"] for booking in saved] == ["Anna Miller"]
