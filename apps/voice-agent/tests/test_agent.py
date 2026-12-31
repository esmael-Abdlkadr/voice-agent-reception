import asyncio

import pytest
from livekit.agents import Agent, llm

from app.agent import Receptionist
from app.backend import CallRecord


@pytest.mark.parametrize(
    ("pieces", "said", "early"),
    [
        (["Shall I book ", "it for Anna", "? Yes, book"], "Shall I book it for Anna?", True),
        (["I booked it ", "for Anna."], "I booked it for Anna.", False),
    ],
)
def test_the_record_knows_the_whole_question_before_it_is_spoken(monkeypatch, pieces, said, early):
    async def model(agent, chat_ctx, tools, settings):
        for piece in pieces:
            yield llm.ChatChunk(id="1", delta=llm.ChoiceDelta(content=piece))

    monkeypatch.setattr(Agent.default, "llm_node", model)
    record = CallRecord(None, room="room", agent_id=1, caller="caller")
    record._stream = lambda *args, **fields: None

    async def scenario():
        receptionist = Receptionist(record, instructions="")
        chunks = [chunk async for chunk in receptionist.llm_node(None, [], None)]
        assert "".join(chunk.delta.content for chunk in chunks) == said

    asyncio.run(scenario())
    record.turn("agent", said[:12])
    record.turn("user", "Yes.")
    assert record.guest_answered("book") is early


def test_a_ready_question_is_said_without_a_model(monkeypatch):
    async def model(agent, chat_ctx, tools, settings):
        yield "It is booked."

    monkeypatch.setattr(Agent.default, "llm_node", model)
    record = CallRecord(None, room="room", agent_id=1, caller="caller")
    record.ask_next("Shall I book it for Anna?")

    async def reply(receptionist):
        return [chunk async for chunk in receptionist.llm_node(None, [], None)]

    async def scenario():
        receptionist = Receptionist(record, instructions="")
        assert await reply(receptionist) == ["Shall I book it for Anna?"]
        assert await reply(receptionist) == ["It is booked."]

    asyncio.run(scenario())
