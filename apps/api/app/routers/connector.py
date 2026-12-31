"""The consent page of the chat connector: who is asking, and the user's answer."""
from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import User
from app.schemas import ConnectorAnswer, ConnectorConsent, ConnectorRequest, ConnectorRequestInfo
from app.services import auth_service, connector_auth

router = APIRouter(prefix="/connector", tags=["connector"])


@router.post("/request", response_model=ConnectorRequestInfo)
def describe_request(payload: ConnectorRequest) -> ConnectorRequestInfo:
    request = connector_auth.read_request(payload.request)
    return ConnectorRequestInfo(
        client_name=request["client_name"],
        returns_to=urlsplit(request["redirect_uri"]).netloc,
        refuse_url=connector_auth.refused_url(request),
    )


@router.post("/allow", response_model=ConnectorAnswer)
def allow_request(
    payload: ConnectorConsent,
    user: User = Depends(auth_service.current_user),
    session: Session = Depends(get_session),
) -> ConnectorAnswer:
    request = connector_auth.read_request(payload.request)
    workspace, _ = auth_service.resolve_member_role(session, user, payload.workspace_id)
    return ConnectorAnswer(redirect_url=connector_auth.allowed_url(request, user, workspace.id))
