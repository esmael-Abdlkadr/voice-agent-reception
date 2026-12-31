from datetime import timedelta
from uuid import uuid4

from fastapi.testclient import TestClient

from app.models import RoomType, User, Workspace, WorkspaceMember
from app.services import auth_service, booking


def day(offset):
    return (booking.today() + timedelta(days=offset)).isoformat()


class Hotel:
    def __init__(self, sessions, rooms=(("Deluxe King", 1, 2, 200),)):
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
