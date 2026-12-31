from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.models import Reservation, RoomType, User, Workspace, WorkspaceMember
from app.services import auth_service, booking


def day(offset):
    return (booking.today() + timedelta(days=offset)).isoformat()


class Hotel:
    def __init__(self, sessions, rooms=((("Deluxe King", 1, 2, 200)),)):
        from app.main import app

        self.sessions = sessions
        self.http = TestClient(app)
        with sessions() as session:
            owner = self._user(session)
            workspace = Workspace(
                name="Test hotel", slug=uuid4().hex, created_by_user_id=owner.id
            )
            session.add(workspace)
            session.flush()
            session.add(WorkspaceMember(user_id=owner.id, workspace_id=workspace.id, role="admin"))
            for name, total, guests, rate in rooms:
                session.add(
                    RoomType(
                        workspace_id=workspace.id,
                        name=name,
                        total=total,
                        max_guests=guests,
                        nightly_rate=rate,
                    )
                )
            session.commit()
            self.id = workspace.id
            self.owner = self._headers(owner)

    @staticmethod
    def _user(session):
        user = User(email=f"{uuid4().hex}@test.invalid", name="Test", password_hash="")
        session.add(user)
        session.flush()
        return user

    @staticmethod
    def _headers(user):
        return {"Authorization": f"Bearer {auth_service.create_access_token(user.id)}"}

    def member(self):
        with self.sessions() as session:
            user = self._user(session)
            session.add(WorkspaceMember(user_id=user.id, workspace_id=self.id, role="viewer"))
            session.commit()
            return self._headers(user)

    def call(self, method, path, headers=None, **kwargs):
        return self.http.request(
            method, f"/workspaces/{self.id}{path}", headers=headers or self.owner, **kwargs
        )

    def book(self, start=5, end=7, name="Anna Miller", headers=None, **changes):
        body = {
            "guest_name": name,
            "check_in": day(start),
            "check_out": day(end),
            "room_type": "Deluxe King",
            "num_guests": 2,
            **changes,
        }
        return self.call("POST", "/reservations", headers, json=body)

    def free(self, start=5, end=7):
        dates = {"check_in": day(start), "check_out": day(end), "guests": 2}
        return self.call("GET", "/rooms/availability", params=dates).json()[0]


@pytest.fixture
def hotel(database):
    return Hotel(database)


def test_a_booking_takes_the_room_and_a_cancelled_one_gives_it_back(hotel):
    assert hotel.free()["free"] == 1
    booked = hotel.book()
    assert booked.status_code == 201
    assert booked.json()["status"] == "confirmed"
    assert hotel.free()["free"] == 0
    assert hotel.book(name="David Brown").status_code == 409

    assert hotel.call("POST", f"/reservations/{booked.json()['id']}/cancel").status_code == 200
    assert hotel.free()["free"] == 1


def test_a_full_room_comes_with_other_dates(hotel):
    hotel.book(5, 7)
    assert hotel.free()["other_dates"] == [
        {"check_in": day(7), "check_out": day(9)},
        {"check_in": day(3), "check_out": day(5)},
    ]


def test_two_callers_cannot_take_the_last_room(hotel, database):
    stay = booking.Stay(booking.today() + timedelta(days=5), booking.today() + timedelta(days=7))
    with database() as first, ThreadPoolExecutor(1) as pool:
        room = booking.hold_room(first, hotel.id, "Deluxe King", stay, guests=2)
        second = pool.submit(hotel.book, name="David Brown")
        with pytest.raises(TimeoutError):
            second.result(timeout=1)
        first.add(
            Reservation(
                workspace_id=hotel.id,
                room_type_id=room.id,
                guest_name="Anna Miller",
                check_in=stay.check_in,
                check_out=stay.check_out,
                status="confirmed",
            )
        )
        first.commit()
        assert second.result(timeout=5).status_code == 409


def test_a_stay_can_be_extended_over_its_own_nights(hotel):
    booked = hotel.book(5, 7).json()
    stay = {
        "check_in": day(5),
        "check_out": day(9),
        "room_type": "deluxe king",
        "num_guests": 1,
    }
    changed = hotel.call("PATCH", f"/reservations/{booked['id']}/stay", json=stay)
    assert changed.status_code == 200
    assert changed.json()["check_out"] == day(9)
    assert changed.json()["room_type"] == "Deluxe King"


def test_a_change_to_full_dates_keeps_the_old_booking(hotel):
    first = hotel.book(5, 7).json()
    hotel.book(8, 10, name="David Brown")
    stay = {"check_in": day(8), "check_out": day(10), "room_type": "Deluxe King", "num_guests": 2}
    assert hotel.call("PATCH", f"/reservations/{first['id']}/stay", json=stay).status_code == 409
    kept = hotel.call("GET", "/reservations").json()[0]
    assert (kept["check_in"], kept["status"]) == (day(5), "confirmed")


@pytest.mark.parametrize(
    "changes",
    [
        {"start": -1, "end": 2},
        {"start": 5, "end": 5},
        {"start": 5, "end": 60},
        {"num_guests": 3},
        {"room_type": "Penthouse"},
    ],
)
def test_wrong_details_are_refused(hotel, changes):
    assert hotel.book(**changes).status_code == 422


def test_finding_a_booking_needs_the_full_name_and_the_date(hotel):
    hotel.book(5, 7)

    def find(name, start):
        body = {"guest_name": name, "check_in": day(start)}
        return hotel.call("POST", "/reservations/find", json=body).json()

    assert find("Anna Miller", 5)["guest_name"] == "Anna Miller"
    assert find("Anna Miller", 6) is None
    assert find("Miller", 5) is None


def test_a_member_cannot_touch_the_booking_of_someone_else(hotel):
    booked = hotel.book().json()
    member = hotel.member()
    body = {"guest_name": "Anna Miller", "check_in": day(5)}
    assert hotel.call("POST", "/reservations/find", member, json=body).json() is None
    assert hotel.call("POST", f"/reservations/{booked['id']}/cancel", member).status_code == 404
    status = {"status": "cancelled"}
    assert (
        hotel.call("PATCH", f"/reservations/{booked['id']}", member, json=status).status_code == 403
    )


def test_another_hotel_cannot_reach_the_booking(hotel, database):
    booked = hotel.book().json()
    other = Hotel(database)
    assert other.call("POST", f"/reservations/{booked['id']}/cancel").status_code == 404
    assert hotel.call("GET", "/rooms/board", other.owner).status_code == 403


def test_a_hotel_without_room_types_only_takes_requests(database):
    hotel = Hotel(database, rooms=())
    assert hotel.book(room_type="Any room").json()["status"] == "requested"
    assert hotel.book(room_type="Any room").status_code == 201


def test_a_cancelled_booking_cannot_come_back(hotel):
    booked = hotel.book().json()
    hotel.call("POST", f"/reservations/{booked['id']}/cancel")
    hotel.book(name="David Brown")
    again = hotel.call("PATCH", f"/reservations/{booked['id']}", json={"status": "confirmed"})
    assert again.status_code == 409


def test_the_board_counts_free_rooms_for_each_night(hotel):
    hotel.book(1, 3)
    row = hotel.call("GET", "/rooms/board").json()["rooms"][0]
    assert row["free"][:4] == [1, 0, 0, 1]


def test_a_room_type_with_bookings_cannot_be_removed(hotel):
    hotel.book()
    assert hotel.call("PUT", "/rooms", json=[]).status_code == 409
    assert hotel.call("PUT", "/rooms", hotel.member(), json=[]).status_code == 403


def test_room_types_can_be_edited_and_added(hotel):
    [room] = hotel.call("GET", "/rooms/board").json()["rooms"]
    new = {"name": "Garden Suite", "total": 2, "max_guests": 4, "nightly_rate": 300}
    kept = {key: room[key] for key in ("id", "name", "max_guests", "nightly_rate")}
    saved = hotel.call("PUT", "/rooms", json=[{**kept, "total": 3}, new])
    assert [(r["name"], r["total"]) for r in saved.json()] == [("Deluxe King", 3), ("Garden Suite", 2)]
    assert hotel.call("PUT", "/rooms", json=[new, new]).status_code == 422
