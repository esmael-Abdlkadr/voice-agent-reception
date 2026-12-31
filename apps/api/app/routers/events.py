"""Server-Sent Events stream of live call activity for the dashboard.

EventSource cannot send an Authorization header, so the token is a query
parameter. On connect the stream sends every active call, then each new
event. It closes after STREAM_SECONDS; the browser reconnects by itself and
continues from the last event id.
"""
from __future__ import annotations

import asyncio
import json
import time
from typing import AsyncIterator

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionFactory, get_session
from app.models import Call, User, WorkspaceMember
from app.schemas import CallSummary
from app.services import auth_service
from app.services import events

STREAM_SECONDS = 50
POLL_SECONDS = 1.0

router = APIRouter(prefix="/events", tags=["events"])


def _roles(user: User) -> dict[int, str]:
    with SessionFactory() as session:
        rows = session.execute(
            select(WorkspaceMember.workspace_id, WorkspaceMember.role).where(
                WorkspaceMember.user_id == user.id
            )
        )
        return {workspace_id: role for workspace_id, role in rows}


def _can_see(user: User, roles: dict[int, str], workspace_id: int, owner_id: int | None) -> bool:
    return roles.get(workspace_id) in ("owner", "admin") or owner_id == user.id


def _current_user_from_token(
    token: str = Query(..., description="Bearer token (EventSource can't send headers)"),
    session: Session = Depends(get_session, scope="function"),
) -> User:
    """Re-implements the bearer-token check using a query param token. We
    can't reuse auth_service.current_user because that requires an
    Authorization header that EventSource never sends. The session closes before the stream
    starts, so an open page does not hold a database connection."""
    user_id = auth_service.user_id_from_token(token)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
        )
    user = session.get(User, user_id)
    if user is None or user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="User no longer active"
        )
    return user


def _active_calls(user: User, roles: dict[int, str]) -> list[dict]:
    with SessionFactory() as session:
        calls = session.scalars(
            select(Call)
            .where(Call.workspace_id.in_(roles), Call.status == "active")
            .order_by(Call.started_at.desc())
        ).all()
    return [
        {
            "type": "call",
            "workspace_id": call.workspace_id,
            "call_id": call.id,
            "data": CallSummary.model_validate(call).model_dump(mode="json"),
        }
        for call in calls
        if _can_see(user, roles, call.workspace_id, call.owner_user_id)
    ]


def _message(payload: dict, event_id: int | None = None) -> str:
    prefix = f"id: {event_id}\n" if event_id is not None else ""
    return f"{prefix}data: {json.dumps(payload)}\n\n"


async def _stream(user: User, last_event_id: int | None) -> AsyncIterator[str]:
    roles = await run_in_threadpool(_roles, user)
    cursor = last_event_id
    if cursor is None:
        cursor = await run_in_threadpool(events.latest_id)
    yield f"retry: 1000\nid: {cursor}\n\n"
    for payload in await run_in_threadpool(_active_calls, user, roles):
        yield _message(payload)

    deadline = time.monotonic() + STREAM_SECONDS
    while time.monotonic() < deadline:
        for event in await run_in_threadpool(events.events_after, cursor, set(roles)):
            cursor = event.id
            if _can_see(user, roles, event.workspace_id, event.owner_user_id):
                yield _message(event.payload, event.id)
        await asyncio.sleep(POLL_SECONDS)


@router.get("")
async def stream(
    user: User = Depends(_current_user_from_token),
    last_event_id: int | None = Header(default=None),
) -> StreamingResponse:
    return StreamingResponse(
        _stream(user, last_event_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )
