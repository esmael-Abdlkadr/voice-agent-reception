import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest

from app import memory
from app.backend import CallRecord

KNOWN = {
    "name": "Anna Miller",
    "last_summary": "Booked a Deluxe King.",
    "notes": ["Likes a high floor"],
    "last_call_at": "2026-12-30T10:00:00+00:00",
}


class FakeBackend:
    def __init__(self):
        self.saved = []

    async def request(self, method, path, **kwargs):
        if path == "/callers/remember":
            self.saved.append(kwargs["json"])
        return httpx.Response(204, request=httpx.Request(method, "http://test"))


class FakeModel:
    def __init__(self, answer):
        self.answer = answer
        self.asked = []

    def chat(self, *, chat_ctx):
        self.asked.append(chat_ctx)

        async def collect():
            return SimpleNamespace(text=self.answer)

        return SimpleNamespace(collect=collect)


def remember(answer, *turns, known=None):
    backend, model = FakeBackend(), FakeModel(answer)

    async def run():
        record = CallRecord(backend, room="room", agent_id=1, caller="caller")
        for role, text in turns:
            record.turn(role, text)
        await memory.remember(backend, record, model, known, None)

    asyncio.run(run())
    return backend.saved, model.asked


def answer(**changes):
    return json.dumps({"name": None, "summary": "Asked about parking.", "notes": [], **changes})


def test_a_known_caller_is_welcomed_by_first_name():
    assert memory.greeting("How can I help?", KNOWN) == "Welcome back, Anna. How can I help?"
    assert memory.greeting("How can I help?", {**KNOWN, "name": None}).startswith("Welcome back. ")
    assert memory.greeting("How can I help?", None) == "How can I help?"


def test_the_agent_is_told_what_it_knows():
    assert "Likes a high floor" in memory.about(KNOWN)
    assert memory.about(None) == ""


def test_a_call_without_words_is_not_kept():
    assert remember(answer(), ("agent", "Hello, how can I help?")) == ([], [])


def test_the_summary_and_the_notes_are_saved():
    saved, asked = remember(
        "```json\n" + answer(name="Anna Miller", notes=["Has a dog", " "]) + "\n```",
        ("user", "I am Anna Miller and I have a dog."),
        known=KNOWN,
    )
    assert (saved[0]["name"], saved[0]["notes"]) == ("Anna Miller", ["Has a dog"])
    assert "Likes a high floor" in asked[0].items[0].text_content


def test_a_known_name_stays_on_the_call():
    backend = FakeBackend()

    async def run():
        record = CallRecord(backend, room="room", agent_id=1, caller="caller")
        record.known_name = "Anna Miller"
        record.turn("user", "Under my name, please.")
        assert record.knows_guest("anna miller")
        assert not record.knows_guest("David Brown")
        await memory.remember(backend, record, FakeModel(answer()), KNOWN, None)

    asyncio.run(run())
    assert backend.saved[0]["name"] == "Anna Miller"


def test_a_name_nobody_said_is_dropped():
    saved, _ = remember(answer(name="Maya Stone"), ("user", "How much is parking?"))
    assert saved[0]["name"] is None


@pytest.mark.parametrize("bad", ["", "Sorry, I cannot do that.", '{"summary": ""}', '{"notes": 3}'])
def test_an_answer_that_is_not_usable_saves_nothing(bad):
    assert remember(bad, ("user", "How much is parking?"))[0] == []
