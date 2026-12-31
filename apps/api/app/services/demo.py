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
    Reservation,
    UsageCounter,
    User,
    Workspace,
    WorkspaceMember,
)
from app.services import auth_service, usage
from app.services.vector_store import store

TEMPLATE_SLUG = "demo-template"
GUEST_LIFETIME = timedelta(days=2)
MAX_GUEST_UPLOAD_BYTES = 1024 * 1024


def limit_sessions(session: Session, request: Request) -> None:
    usage.take(session, "demo", usage.visitor_key(request), 6, 120, "demo sessions")


def limit_calls(session: Session, user: User, request: Request) -> None:
    if user.is_guest:
        usage.take(session, "call", usage.visitor_key(request), 5, 25, "calls")


def limit_uploads(session: Session, user: User, size: int) -> None:
    if not user.is_guest:
        return
    if size > MAX_GUEST_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Files in the demo can be up to 1 MB")
    usage.take(session, "upload", str(user.id), 3, 30, "document uploads")


def limit_searches(session: Session, user: User | None) -> None:
    if user is not None and user.is_guest:
        usage.take(session, "search", str(user.id), 60, 500, "document searches")


def _copy(row, skip: tuple[str, ...] = (), **changes):
    columns = [c.name for c in row.__table__.columns if c.name not in ("id", *skip)]
    values = {name: getattr(row, name) for name in columns}
    return type(row)(**{**values, **changes})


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

    for row in session.scalars(select(Reservation).where(Reservation.workspace_id == template.id)):
        session.add(
            _copy(row, workspace_id=workspace.id, owner_user_id=guest.id, call_id=None)
        )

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
    session.execute(delete(LiveEvent).where(LiveEvent.created_at < now - timedelta(days=1)))
    session.execute(delete(UsageCounter).where(UsageCounter.day < now.date() - timedelta(days=7)))
    session.commit()
    return len(expired)
