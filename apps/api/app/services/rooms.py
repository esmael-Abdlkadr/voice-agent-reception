"""LiveKit room tokens for callers and for people who join a call."""
from __future__ import annotations

import json
import uuid
from datetime import timedelta

from fastapi import HTTPException
from livekit import api
from livekit.protocol.agent_dispatch import RoomAgentDispatch
from livekit.protocol.room import RoomConfiguration

from app.config import settings
from app.models import Agent, User
from app.schemas import RoomToken
from app.services import auth_service

GUEST_CALL_SECONDS = 180
FULL_CALL_SECONDS = 1800
_JOIN_WINDOW = timedelta(minutes=5)


def _access_token(identity: str, room: str) -> api.AccessToken:
    if not (settings.livekit_url and settings.livekit_api_key and settings.livekit_api_secret):
        raise HTTPException(status_code=503, detail="Calls are not configured on this server")
    return (
        api.AccessToken(settings.livekit_api_key, settings.livekit_api_secret)
        .with_identity(identity)
        .with_ttl(_JOIN_WINDOW)
        .with_grants(api.VideoGrants(room_join=True, room=room))
    )


def caller_token(agent: Agent, user: User) -> RoomToken:
    """Open a new room and ask the voice worker to answer in it.

    The worker gets its own access key that lasts a little longer than the
    call, so the caller's sign-in is never shared with the room.
    """
    room = f"ws{agent.workspace_id}-{uuid.uuid4().hex[:10]}"
    identity = f"caller-{uuid.uuid4().hex[:8]}"
    max_seconds = GUEST_CALL_SECONDS if user.is_guest else FULL_CALL_SECONDS
    dispatch = {
        "workspace_id": agent.workspace_id,
        "agent_id": agent.id,
        "caller_identity": identity,
        "max_seconds": max_seconds,
        "api_token": auth_service.create_access_token(
            user.id, timedelta(seconds=max_seconds, minutes=10)
        ),
    }
    config = RoomConfiguration(
        max_participants=4,
        empty_timeout=60,
        departure_timeout=10,
        agents=[
            RoomAgentDispatch(
                agent_name=settings.livekit_agent_name, metadata=json.dumps(dispatch)
            )
        ],
    )
    token = _access_token(identity, room).with_room_config(config).to_jwt()
    return RoomToken(
        token=token, url=settings.livekit_url, room=room, identity=identity, max_seconds=max_seconds
    )


def operator_token(room: str, operator: User) -> RoomToken:
    identity = f"operator-{operator.id}-{uuid.uuid4().hex[:6]}"
    return RoomToken(
        token=_access_token(identity, room).to_jwt(),
        url=settings.livekit_url,
        room=room,
        identity=identity,
    )
