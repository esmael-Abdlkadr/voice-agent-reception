"""Starts a browser call: checks access and limits, then returns a room token."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Agent, User
from app.schemas import RoomToken
from app.services import auth_service, demo
from app.services.rooms import caller_token

router = APIRouter(prefix="/livekit", tags=["livekit"])


class TokenRequest(BaseModel):
    workspace_id: int
    agent_id: int | None = None


@router.post("/token", response_model=RoomToken)
def create_token(
    payload: TokenRequest,
    request: Request,
    user: User = Depends(auth_service.current_user),
    session: Session = Depends(get_session),
) -> RoomToken:
    workspace, _role = auth_service._resolve_member_role(session, user, payload.workspace_id)

    statement = select(Agent).where(Agent.workspace_id == workspace.id, Agent.is_active.is_(True))
    if payload.agent_id is not None:
        statement = statement.where(Agent.id == payload.agent_id)
    agent = session.scalars(statement.order_by(Agent.created_at).limit(1)).first()
    if agent is None:
        raise HTTPException(status_code=404, detail="No active agent to answer this call")

    demo.limit_calls(session, user, request)
    return caller_token(agent, user)
