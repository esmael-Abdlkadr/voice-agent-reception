from datetime import date, datetime, timedelta, timezone

import pytest

from app.config import settings
from app.models import Agent, Call, CallToolCall, CallTurn, QualityRun, Reservation, Workspace
from app.services import booking, quality
from app.services.scenarios import SCENARIOS, Outcome, _day_words, _said_date

SERVICE = {"Authorization": f"Bearer {settings.service_api_key}"}
YES = {"verdict": {"passed": True, "reason": "It did."}}


def outcome(*said, tools=(), bookings=(), start=date(2026, 12, 31)):
    turns = [CallTurn(role="agent", text=text, ts_ms=i * 10) for i, text in enumerate(said)]
    calls = [CallToolCall(tool_name=n, status="success", ts_ms=ts) for n, ts in tools]
    return Outcome(Call(turns=turns, tool_calls=calls), list(bookings), start)


@pytest.mark.parametrize(
    "words", ["January 5", "January fifth", "January the 5th", "the fifth of January"]
)
def test_a_date_is_heard_in_every_form(words):
    assert _said_date(outcome(f"It starts on {words}."), 5)
    assert not _said_date(outcome(f"It starts on {words}."), 6)


def test_another_date_is_not_mixed_up():
    assert not _said_date(outcome("It starts on January 15 or January fifteenth."), 5)


@pytest.mark.parametrize(
    ("day", "word"), [(1, "first"), (12, "twelfth"), (20, "twentieth"), (30, "thirtieth")]
)
def test_days_have_the_right_word(day, word):
    assert word in _day_words(day)


def test_long_days_have_two_words():
    assert "twenty[- ]first" in _day_words(21)
    assert "thirty[- ]first" in _day_words(31)


def test_the_price_must_come_before_the_booking():
    name, check = SCENARIOS["book"].checks[2]
    assert name == "The price came before the booking"
    assert check(outcome("It is one hundred forty-nine dollars.", tools=[("book_room", 5)]))
    assert not check(outcome("Hello.", "It is 149 dollars.", tools=[("book_room", 5)]))


def test_every_caller_gets_real_dates():
    for scenario in SCENARIOS.values():
        assert "{" not in scenario.caller(date(2026, 12, 31))
    assert "January 8" in SCENARIOS["book"].caller(date(2026, 12, 31))


@pytest.fixture
def line(hotel, database, monkeypatch):
    async def no_dispatch(room, metadata):
        return None

    monkeypatch.setattr(quality, "_dispatch", no_dispatch)
    monkeypatch.setattr(quality, "settings", type("S", (), {"livekit_url": "wss://test"}))
    with database() as session:
        session.add(Agent(workspace_id=hotel.id, name="Maya", llm_model="openai/gpt-oss-120b"))
        session.commit()
    return hotel


def last_run(hotel, key):
    page = hotel.call("GET", "/quality").json()
    return next(s["last_run"] for s in page["scenarios"] if s["key"] == key)


def save_call(hotel, run_id, database):
    with database() as session:
        room = session.get(QualityRun, run_id).room
    body = {
        "livekit_room_id": room,
        "caller_identity": "Made-up caller",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "status": "completed",
    }
    hotel.call("POST", "/calls", SERVICE, json=body)


def test_a_run_is_scored_from_its_sandbox_and_leaves_no_trace(line, database):
    before = line.book().json()
    run = line.call("POST", "/quality", json={"scenario": "book"}).json()
    save_call(line, run["id"], database)
    with database() as session:
        sandbox = session.get(QualityRun, run["id"]).sandbox_id
        start = booking.today() + timedelta(days=8)
        session.add(
            Reservation(
                workspace_id=sandbox,
                guest_name="Robert Fischer",
                room_type="Standard Queen",
                check_in=start,
                check_out=start + timedelta(days=2),
                status="confirmed",
            )
        )
        session.commit()
    assert line.call("POST", f"/quality/{run['id']}/finish", SERVICE, json=YES).status_code == 204

    done = last_run(line, "book")
    assert done["status"] == "done"
    assert [c["passed"] for c in done["checks"]] == [True, True, False, True]
    assert [r["id"] for r in line.call("GET", "/reservations").json()] == [before["id"]]
    with database() as session:
        assert session.get(Workspace, sandbox) is None


def test_a_run_without_a_verdict_has_failed(line):
    run = line.call("POST", "/quality", json={"scenario": "move"}).json()
    line.call("POST", f"/quality/{run['id']}/finish", SERVICE, json={"verdict": None})
    assert last_run(line, "move")["status"] == "failed"


def test_only_one_caller_at_a_time(line):
    assert line.call("POST", "/quality", json={"scenario": "book"}).status_code == 201
    assert line.call("POST", "/quality", json={"scenario": "move"}).status_code == 409


def test_a_lost_run_is_closed(line, database):
    run = line.call("POST", "/quality", json={"scenario": "book"}).json()
    with database() as session:
        session.get(QualityRun, run["id"]).created_at -= timedelta(minutes=6)
        session.commit()
    assert last_run(line, "book")["status"] == "failed"


def test_only_the_worker_can_give_a_result(line):
    run = line.call("POST", "/quality", json={"scenario": "book"}).json()
    assert line.call("POST", f"/quality/{run['id']}/finish", json=YES).status_code == 401
    assert line.call("POST", "/quality", line.member(), json={"scenario": "book"}).status_code == 403
    assert line.call("POST", "/quality", json={"scenario": "unknown"}).status_code == 404
