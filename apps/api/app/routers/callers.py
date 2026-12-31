"""What the voice agent remembers about people who called before.

A phone caller is known by the number, and a browser caller by the account.
The key always comes from the server side, so nobody can ask for the memory
of someone else.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Call, Caller, User, Workspace
from app.schemas import CallerPublic, CallerRecall, CallMemory
from app.services import auth_service, events

router = APIRouter(prefix="/workspaces/{workspace_id}/callers", tags=["callers"])


def _key(user: User | None, phone: str | None) -> str | None:
    if user is not None:
        return f"user:{user.id}"
    return f"phone:{phone}" if phone else None


@router.get("", response_model=list[CallerPublic])
def list_callers(
    workspace: Workspace = Depends(auth_service.require_workspace_role("admin")),
    session: Session = Depends(get_session),
) -> list[CallerPublic]:
    callers = session.scalars(
        select(Caller)
        .where(Caller.workspace_id == workspace.id)
        .order_by(Caller.last_call_at.desc())
        .limit(200)
    )
    return [CallerPublic.model_validate(caller) for caller in callers]


@router.delete("/{caller_id}", status_code=status.HTTP_204_NO_CONTENT)
def forget_caller(
    caller_id: int,
    workspace: Workspace = Depends(auth_service.require_workspace_role("admin")),
    session: Session = Depends(get_session),
) -> Response:
    caller = session.get(Caller, caller_id)
    if caller is None or caller.workspace_id != workspace.id:
        raise HTTPException(status_code=404, detail="Guest not found")
    session.delete(caller)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/recall", response_model=CallerPublic | None)
def recall_caller(
    payload: CallerRecall,
    workspace: Workspace = Depends(auth_service.require_workspace_role("viewer")),
    user: User | None = Depends(auth_service.optional_user),
    session: Session = Depends(get_session),
) -> CallerPublic | None:
    key = _key(user, payload.phone)
    caller = session.scalars(
        select(Caller).where(Caller.workspace_id == workspace.id, Caller.key == key)
    ).one_or_none()
    return CallerPublic.model_validate(caller) if caller else None


@router.post("/remember", status_code=status.HTTP_204_NO_CONTENT)
def remember_call(
    payload: CallMemory,
    workspace: Workspace = Depends(auth_service.require_workspace_role("viewer")),
    user: User | None = Depends(auth_service.optional_user),
    session: Session = Depends(get_session),
) -> Response:
    """Save the summary on the call and update the memory of this caller."""
    call = session.scalars(
        select(Call).where(
            Call.workspace_id == workspace.id, Call.livekit_room_id == payload.livekit_room_id
        )
    ).one_or_none()
    if call is None or (user is not None and call.owner_user_id != user.id):
        raise HTTPException(status_code=404, detail="Call not found")
    call.summary = payload.summary
    call.caller_name = payload.name

    if key := _key(user, payload.phone):
        new = insert(Caller).values(
            workspace_id=workspace.id,
            key=key,
            name=payload.name,
            phone=payload.phone,
            notes=payload.notes,
            last_summary=payload.summary,
            call_count=1,
            last_call_at=datetime.now(timezone.utc),
        )
        session.execute(
            new.on_conflict_do_update(
                constraint="uq_callers_workspace_key",
                set_={
                    "name": func.coalesce(new.excluded.name, Caller.name),
                    "notes": new.excluded.notes,
                    "last_summary": new.excluded.last_summary,
                    "call_count": Caller.call_count + 1,
                    "last_call_at": new.excluded.last_call_at,
                },
            )
        )
    session.flush()
    events.publish_call(session, call)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
