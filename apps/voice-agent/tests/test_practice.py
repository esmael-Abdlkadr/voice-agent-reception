import asyncio
from types import SimpleNamespace

import pytest
from livekit.agents import APIConnectionError

from app import practice
from app.practice import HANG_UP, NoAnswer, judge, next_line, play


@pytest.mark.parametrize(
    ("answer", "words"),
    [
        ("Yes, please.", "Yes, please."),
        (HANG_UP, ""),
        (f" {HANG_UP} ", ""),
        (f"Thank you, goodbye. {HANG_UP}", "Thank you, goodbye."),
        ("I need a room.\n\nReceptionist: Of course.", "I need a room."),
    ],
)
def test_the_caller_says_one_line_at_a_time(answer, words):
    assert next_line(answer) == words


class Model:
    """Gives the prepared answers one by one, and raises the ones that are errors."""

    def __init__(self, *answers):
        self.answers = list(answers)

    def chat(self, *, chat_ctx):
        async def collect():
            answer = self.answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return SimpleNamespace(text=answer)

        return SimpleNamespace(collect=collect)


class Record:
    def __init__(self, answers=True):
        self.answers = answers

    def transcript(self):
        return "Receptionist: Hello."

    def actions(self):
        return "none"

    def agent_answered(self):
        return self.answers

    def last_said(self, role):
        return "Of course."


class Session:
    def __init__(self):
        self.heard = []

    async def generate_reply(self, *, user_input):
        self.heard.append(user_input)


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(practice, "RETRY_SECONDS", 0)
    monkeypatch.setattr(practice, "SECONDS_PER_WORD", 0)


LIMIT = APIConnectionError("The free limit is reached")


def test_the_caller_talks_until_it_hangs_up():
    session = Session()
    asyncio.run(play(session, Record(), Model("A room, please.", "Yes.", HANG_UP), "", "Hello"))
    assert session.heard == ["A room, please.", "Yes."]


def test_a_reached_limit_is_tried_again():
    session = Session()
    asyncio.run(play(session, Record(), Model(LIMIT, LIMIT, "Hi.", HANG_UP), "", "Hello"))
    assert session.heard == ["Hi."]


def test_a_limit_that_stays_ends_the_call():
    with pytest.raises(APIConnectionError):
        asyncio.run(play(Session(), Record(), Model(LIMIT, LIMIT, LIMIT), "", "Hello"))


def test_a_silent_receptionist_gets_no_score():
    with pytest.raises(NoAnswer):
        asyncio.run(play(Session(), Record(answers=False), Model("Hi."), "", "Hello"))


@pytest.mark.parametrize("answer", ["I think so.", '{"passed": true}', ""])
def test_an_unclear_verdict_is_no_verdict(answer):
    assert asyncio.run(judge(Model(answer), Record(), "It was kind")) is None


def test_a_verdict_has_a_reason():
    answer = 'Here it is: {"reason": "It said sorry.", "passed": true}'
    assert asyncio.run(judge(Model(answer), Record(), "It was kind")) == {
        "reason": "It said sorry.",
        "passed": True,
    }
