"""The public demo: each visitor gets a private copy of a made-up hotel workspace."""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    Agent,
    Call,
    KnowledgeDoc,
    LiveEvent,
    QualityRun,
    Reservation,
    RoomType,
    UsageCounter,
    User,
    Workspace,
    WorkspaceMember,
)
from app.services import auth_service, booking, usage
from app.services.vector_store import store

TEMPLATE_SLUG = "demo-template"
SANDBOX_PREFIX = "sandbox-"
GUEST_LIFETIME = timedelta(days=2)
MAX_GUEST_UPLOAD_BYTES = 1024 * 1024

ROOM_TYPES = (
    ("Standard Queen", 5, 2, 149),
    ("Deluxe King", 4, 2, 209),
    ("Twin Double", 3, 4, 229),
    ("Executive Suite", 2, 3, 379),
)
BOOKINGS = (
    ("Standard Queen", "Omar Haddad", 0, 3, 1),
    ("Standard Queen", "Julia Weber", 1, 2, 2),
    ("Standard Queen", "Lucas Martin", 4, 4, 2),
    ("Standard Queen", "Mei Tanaka", 5, 2, 1),
    ("Standard Queen", "Sara Lind", 9, 3, 2),
    ("Deluxe King", "Anna Miller", 5, 3, 2),
    ("Deluxe King", "Peter Novak", 4, 3, 2),
    ("Deluxe King", "Grace Okafor", 5, 2, 1),
    ("Deluxe King", "Daniel Costa", 6, 2, 2),
    ("Deluxe King", "Emma Clark", 11, 2, 2),
    ("Twin Double", "David Brown", 2, 4, 4),
    ("Twin Double", "Laura Rossi", 3, 2, 3),
    ("Twin Double", "Nora Hansen", 4, 3, 4),
    ("Executive Suite", "James Carter", 1, 5, 2),
    ("Executive Suite", "Priya Shah", 3, 4, 3),
)


def limit_sessions(session: Session, request: Request) -> None:
    usage.take(session, "demo", usage.visitor_key(request), 6, 120, "demo sessions")


def limit_calls(session: Session, user: User, request: Request) -> None:
    if user.is_guest:
        usage.take(session, "call", usage.visitor_key(request), 5, 25, "calls")


def limit_quality_runs(session: Session, user: User, request: Request) -> None:
    if user.is_guest:
        usage.take(session, "quality", usage.visitor_key(request), 2, 6, "made-up callers")


def limit_uploads(session: Session, user: User, size: int) -> None:
    if not user.is_guest:
        return
    if size > MAX_GUEST_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Files in the demo can be up to 1 MB")
    usage.take(session, "upload", str(user.id), 3, 30, "document uploads")


def limit_searches(session: Session, user: User | None) -> None:
    if user is not None and user.is_guest:
        usage.take(session, "search", str(user.id), 60, 500, "document searches")


def limit_connector(session: Session, user: User) -> None:
    if user.is_guest:
        usage.take(session, "connector", str(user.id), 150, 2000, "connector requests")


def _copy(row, skip: tuple[str, ...] = (), **changes):
    columns = [c.name for c in row.__table__.columns if c.name not in ("id", *skip)]
    values = {name: getattr(row, name) for name in columns}
    return type(row)(**{**values, **changes})


def add_sample_hotel(session: Session, workspace: Workspace, guest: User | None = None) -> None:
    """Rooms, and bookings that start from today, so there are always full and free nights ahead."""
    rooms = {
        name: RoomType(
            workspace_id=workspace.id,
            name=name,
            total=total,
            max_guests=max_guests,
            nightly_rate=rate,
        )
        for name, total, max_guests, rate in ROOM_TYPES
    }
    session.add_all(rooms.values())
    session.flush()
    today = booking.today()
    session.add_all(
        Reservation(
            workspace_id=workspace.id,
            owner_user_id=guest.id if guest else None,
            room_type_id=rooms[room].id,
            room_type=room,
            guest_name=name,
            check_in=today + timedelta(days=start),
            check_out=today + timedelta(days=start + nights),
            num_guests=guests,
            status="confirmed",
        )
        for room, name, start, nights, guests in BOOKINGS
    )


def start_session(session: Session) -> tuple[str, User]:
    template = session.scalars(select(Workspace).where(Workspace.slug == TEMPLATE_SLUG)).first()
    if template is None:
        raise HTTPException(status_code=503, detail="The demo is not set up on this server")

    code = secrets.token_hex(5)
    guest = User(
        email=f"guest-{code}@demo.invalid",
        name="Demo guest",
        password_hash="",
        is_guest=True,
    )
    session.add(guest)
    session.flush()
    workspace = Workspace(name=template.name, slug=f"demo-{code}", created_by_user_id=guest.id)
    session.add(workspace)
    session.flush()
    session.add(WorkspaceMember(user_id=guest.id, workspace_id=workspace.id, role="admin"))

    agents = {}
    for agent in session.scalars(select(Agent).where(Agent.workspace_id == template.id)):
        agents[agent.id] = _copy(agent, workspace_id=workspace.id)
        session.add(agents[agent.id])
    session.flush()

    calls = {}
    for call in session.scalars(
        select(Call).where(Call.workspace_id == template.id, Call.status != "active")
    ):
        copied = _copy(
            call,
            workspace_id=workspace.id,
            owner_user_id=guest.id,
            agent_id=agents[call.agent_id].id if call.agent_id in agents else None,
            livekit_room_id=f"sample-{code}-{call.id}",
        )
        copied.turns = [_copy(turn, skip=("call_id",)) for turn in call.turns]
        copied.tool_calls = [_copy(item, skip=("call_id",)) for item in call.tool_calls]
        session.add(copied)
        calls[call.id] = copied
    session.flush()

    for run in session.scalars(
        select(QualityRun).where(
            QualityRun.workspace_id == template.id, QualityRun.status == "done"
        )
    ):
        session.add(
            _copy(
                run,
                workspace_id=workspace.id,
                room=f"sample-{code}-{run.id}",
                call_id=calls[run.call_id].id if run.call_id in calls else None,
            )
        )

    add_sample_hotel(session, workspace, guest)

    documents = []
    for doc in session.scalars(select(KnowledgeDoc).where(KnowledgeDoc.workspace_id == template.id)):
        copied = _copy(doc, workspace_id=workspace.id, uploaded_by_user_id=guest.id)
        session.add(copied)
        documents.append((doc, copied))
    session.commit()

    for source, target in documents:
        store.copy(source, target)

    return auth_service.create_access_token(guest.id, GUEST_LIFETIME), guest


def remove_old_data(session: Session) -> int:
    """Delete expired guests with everything they made, and old counters and events."""
    now = datetime.now(timezone.utc)
    expired = list(
        session.scalars(
            select(User.id).where(User.is_guest.is_(True), User.created_at < now - GUEST_LIFETIME)
        )
    )
    workspaces = select(Workspace.id).where(Workspace.created_by_user_id.in_(expired))
    for doc in session.scalars(select(KnowledgeDoc).where(KnowledgeDoc.workspace_id.in_(workspaces))):
        store.delete(doc)
    session.execute(delete(Workspace).where(Workspace.created_by_user_id.in_(expired)))
    session.execute(delete(User).where(User.id.in_(expired)))
    session.execute(
        delete(Workspace).where(
            Workspace.slug.startswith(SANDBOX_PREFIX), Workspace.created_at < now - timedelta(hours=1)
        )
    )
    session.execute(delete(LiveEvent).where(LiveEvent.created_at < now - timedelta(days=1)))
    session.execute(delete(UsageCounter).where(UsageCounter.day < now.date() - timedelta(days=7)))
    session.commit()
    return len(expired)
