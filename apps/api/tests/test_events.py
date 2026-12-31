from app.db import engine
from app.routers import events


def test_an_open_page_holds_no_database_connection(hotel, monkeypatch):
    async def held(user, last_event_id):
        yield str(engine.pool.checkedout())

    monkeypatch.setattr(events, "_stream", held)
    token = hotel.owner["Authorization"].removeprefix("Bearer ")
    assert hotel.http.get("/events", params={"token": token}).text == "0"


def test_a_wrong_token_is_refused(hotel):
    assert hotel.http.get("/events", params={"token": "wrong"}).status_code == 401
