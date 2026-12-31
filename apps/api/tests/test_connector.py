import base64
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.connector import CARD
from app.models import User
from app.services import auth_service, connector_auth, usage
from tests.hotel import Hotel, day

BACK = "https://claude.ai/api/mcp/auth_callback"
VERIFIER = "a" * 64
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).decode().rstrip("=")


@pytest.fixture(scope="session")
def chat(database):
    from app.main import app

    object.__setattr__(settings, "web_origins", ("https://hotel.example",))
    with TestClient(app, base_url=settings.api_public_url, follow_redirects=False) as client:
        yield client


class Connection:
    def __init__(self, chat, hotel):
        self.chat = chat
        self.hotel = hotel
        self.client_id = register(chat).json()["client_id"]
        self.token = self.exchange(self.code()).json()["access_token"]

    def request(self, **changes):
        params = {
            "client_id": self.client_id,
            "redirect_uri": BACK,
            "response_type": "code",
            "code_challenge": CHALLENGE,
            "code_challenge_method": "S256",
            "state": "abc",
            "resource": connector_auth.RESOURCE,
            **changes,
        }
        return self.chat.get("/authorize", params=params)

    def code(self):
        page = self.request().headers["location"]
        assert page.startswith("https://hotel.example/connect?")
        [request] = parse_qs(urlsplit(page).query)["request"]
        answer = self.chat.post(
            "/connector/allow",
            json={"request": request, "workspace_id": self.hotel.id},
            headers=self.hotel.owner,
        )
        back = parse_qs(urlsplit(answer.json()["redirect_url"]).query)
        assert back["state"] == ["abc"]
        return back["code"][0]

    def exchange(self, code, **changes):
        form = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": BACK,
            "client_id": self.client_id,
            "code_verifier": VERIFIER,
            **changes,
        }
        return self.chat.post("/token", data=form)

    def rpc(self, method, params=None, token=None):
        return self.chat.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
            headers={
                "Authorization": f"Bearer {token or self.token}",
                "Accept": "application/json, text/event-stream",
            },
        )

    def tool(self, name, **arguments):
        return self.rpc("tools/call", {"name": name, "arguments": arguments}).json()["result"]

    def book(self, **changes):
        return self.tool(
            "book_room",
            **{
                "guest_name": "Anna Miller",
                "room_type": "Deluxe King",
                "check_in": day(5),
                "check_out": day(7),
                "guests": 2,
                "agreed_total": 400,
                **changes,
            },
        )


def register(chat, uri=BACK):
    return chat.post("/register", json={"client_name": "Claude", "redirect_uris": [uri]})


@pytest.fixture
def claude(chat, hotel):
    return Connection(chat, hotel)


def error(result):
    assert result["isError"]
    return result["content"][0]["text"]


def test_a_chat_app_without_a_sign_in_learns_where_to_get_one(chat):
    answer = chat.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert answer.status_code == 401
    [address] = [
        part.split('"')[1]
        for part in answer.headers["www-authenticate"].split(", ")
        if part.strip().removeprefix("Bearer ").startswith("resource_metadata=")
    ]
    resource = chat.get(urlsplit(address).path).json()
    assert resource["resource"] == connector_auth.RESOURCE
    server = chat.get("/.well-known/oauth-authorization-server").json()
    assert server["issuer"] == resource["authorization_servers"][0]
    assert server["code_challenge_methods_supported"] == ["S256"]


@pytest.mark.parametrize(
    "uri", ["http://bad.example/back", "javascript:alert(1)", "https://" + "a" * 600]
)
def test_an_unsafe_return_address_is_refused(chat, uri):
    assert register(chat, uri).status_code == 400


def test_a_code_only_returns_to_the_registered_address(claude):
    assert claude.request(redirect_uri="https://bad.example/back").status_code == 400


def test_a_code_works_once_and_only_with_its_secret(claude):
    code = claude.code()
    assert claude.exchange(code, code_verifier="b" * 64).json()["error"] == "invalid_grant"
    assert claude.exchange(code).status_code == 200
    assert claude.exchange(code).json()["error"] == "invalid_grant"


def test_a_code_belongs_to_one_chat_app(chat, claude):
    other = register(chat, "https://other.example/back").json()["client_id"]
    assert claude.exchange(claude.code(), client_id=other).json()["error"] == "invalid_grant"


def test_a_token_for_another_server_is_not_given(claude):
    back = claude.request(resource="https://other.example/mcp").headers["location"]
    assert "error=invalid_target" in back


def test_the_two_sign_ins_do_not_replace_each_other(claude, hotel):
    dashboard = hotel.owner["Authorization"].removeprefix("Bearer ")
    assert claude.rpc("tools/list", token=dashboard).status_code == 401
    assert auth_service.user_id_from_token(claude.token) is None
    assert auth_service.user_id_from_token(claude.code()) is None


def test_nobody_connects_a_hotel_they_do_not_work_at(chat, claude, hotel, database):
    with database() as session:
        stranger = hotel._user(session)
        session.commit()
        headers = hotel._headers(stranger)
    page = claude.request().headers["location"]
    [request] = parse_qs(urlsplit(page).query)["request"]
    answer = chat.post(
        "/connector/allow", json={"request": request, "workspace_id": hotel.id}, headers=headers
    )
    assert answer.status_code == 403


def test_a_removed_user_loses_the_connection(claude, database):
    claims = connector_auth._read(connector_auth.RESOURCE, claude.token)
    with database() as session:
        session.get(User, int(claims["sub"])).status = "disabled"
        session.commit()
    assert claude.rpc("tools/list").status_code == 401


def test_every_tool_says_what_it_does_and_the_card_opens(claude):
    tools = {tool["name"]: tool for tool in claude.rpc("tools/list").json()["result"]["tools"]}
    assert set(tools) == {
        "find_rooms",
        "book_room",
        "find_booking",
        "change_booking",
        "cancel_booking",
        "ask_hotel",
    }
    reads = {name for name, tool in tools.items() if tool["annotations"]["readOnlyHint"]}
    assert reads == {"find_rooms", "find_booking", "ask_hotel"}
    assert tools["cancel_booking"]["annotations"]["destructiveHint"]
    assert tools["find_rooms"]["_meta"]["ui"]["resourceUri"] == CARD
    [card] = claude.rpc("resources/read", {"uri": CARD}).json()["result"]["contents"]
    assert card["mimeType"] == "text/html;profile=mcp-app"
    assert "ui/initialize" in card["text"]


def test_a_booking_from_the_chat_shows_in_the_hotel(claude, hotel):
    stay = {"check_in": day(5), "check_out": day(7), "guests": 2}
    [room] = claude.tool("find_rooms", **stay)["structuredContent"]["rooms"]
    assert (room["free"], room["total_price"]) == (1, 400)

    booked = claude.book()
    assert booked["structuredContent"]["status"] == "confirmed"
    assert json.loads(booked["content"][0]["text"])["total_price"] == 400
    assert hotel.free()["free"] == 0
    assert "full" in error(claude.book(guest_name="David Brown"))

    [room] = claude.tool("find_rooms", **stay)["structuredContent"]["rooms"]
    assert room["free"] == 0 and room["other_dates"]


def test_a_wrong_price_books_nothing(claude, hotel):
    assert "$400" in error(claude.book(agreed_total=1))
    assert hotel.free()["free"] == 1


def test_a_repeated_request_books_one_room(chat, database):
    claude = Connection(chat, Hotel(database, rooms=(("Deluxe King", 3, 2, 200),)))
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda _: claude.book(), range(4)))
    assert not any(answer["isError"] for answer in answers)
    assert sum(bool(answer["structuredContent"]["note"]) for answer in answers) == 3
    assert claude.hotel.free()["free"] == 2


def test_a_booking_moves_and_ends_only_with_the_right_name_and_date(claude, hotel):
    claude.book()
    wrong_date = claude.tool("find_booking", guest_name="Anna Miller", check_in=day(6))
    wrong_name = claude.tool("find_booking", guest_name="David Brown", check_in=day(5))
    assert error(wrong_date) == error(wrong_name)
    assert "no booking" in error(
        claude.tool("cancel_booking", guest_name="David Brown", check_in=day(5))
    )

    move = {
        "guest_name": "Anna Miller",
        "check_in": day(5),
        "new_check_in": day(8),
        "new_check_out": day(11),
        "room_type": "Deluxe King",
        "guests": 2,
    }
    assert "$600" in error(claude.tool("change_booking", **move, agreed_total=400))
    moved = claude.tool("change_booking", **move, agreed_total=600)["structuredContent"]
    assert (moved["check_in"], moved["nights"]) == (day(8), 3)

    ended = claude.tool("cancel_booking", guest_name="Anna Miller", check_in=day(8))
    assert ended["structuredContent"]["status"] == "cancelled"
    assert hotel.free(8, 11)["free"] == 1


@pytest.mark.parametrize(
    "changes, reason",
    [({"check_in": day(-3)}, "in the past"), ({"check_out": day(5)}, "at least one night")],
)
def test_impossible_dates_are_explained(claude, changes, reason):
    assert reason in error(claude.book(**changes))


def test_a_visitor_has_a_daily_limit(chat, claude, database, monkeypatch):
    claims = connector_auth._read(connector_auth.RESOURCE, claude.token)
    with database() as session:
        session.get(User, int(claims["sub"])).is_guest = True
        session.commit()
    taken = []
    monkeypatch.setattr(usage, "take", lambda *args: taken.append(args[1:4]))
    claude.tool("find_booking", guest_name="Anna Miller", check_in=day(5))
    assert taken == [("connector", claims["sub"], 150)]


def test_an_old_connection_has_to_sign_in_again(claude):
    claims = connector_auth._read(connector_auth.RESOURCE, claude.token)
    old = connector_auth._sign(connector_auth.RESOURCE, claims, seconds=-60)
    assert claude.rpc("tools/list", token=old).status_code == 401
