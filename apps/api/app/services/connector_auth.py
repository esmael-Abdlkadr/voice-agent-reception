"""Sign-in for chat apps that use the hotel as a connector (OAuth 2.1 with PKCE).

Client registrations, consent requests, codes and access tokens are signed, not stored.
Each kind has its own audience, so none of them works in place of another one or as a
dashboard sign-in. A code works once, for five minutes.
"""
from __future__ import annotations

import secrets
import time
from typing import Any
from urllib.parse import urlencode, urlsplit

import jwt
from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool
from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    AuthorizeError,
    OAuthAuthorizationServerProvider,
    RefreshToken,
    RegistrationError,
    TokenError,
    construct_redirect_uri,
)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken

from app.config import settings
from app.db import SessionFactory
from app.models import User
from app.services import usage

SCOPE = "hotel"
RESOURCE = f"{settings.api_public_url}/mcp"
GRANT_TYPES = ["authorization_code"]
REQUEST_SECONDS = 600
CODE_SECONDS = 300
MAX_REDIRECT_URIS = 5
MAX_REDIRECT_LENGTH = 500
_ALGORITHM = "HS256"


class HotelCode(AuthorizationCode):
    jti: str
    workspace_id: int


def _sign(audience: str, claims: dict[str, Any], seconds: int | None = None) -> str:
    expiry = {"exp": int(time.time()) + seconds} if seconds else {}
    return jwt.encode(
        {**claims, **expiry, "aud": audience}, settings.jwt_secret, algorithm=_ALGORITHM
    )


def _read(audience: str, token: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[_ALGORITHM], audience=audience)
    except jwt.InvalidTokenError:
        return None


def _is_safe_redirect(uri: str) -> bool:
    parts = urlsplit(uri)
    if len(uri) > MAX_REDIRECT_LENGTH or not parts.hostname:
        return False
    local = parts.hostname in ("localhost", "127.0.0.1", "::1")
    return parts.scheme == "https" or (parts.scheme == "http" and local)


def read_request(token: str) -> dict[str, Any]:
    request = _read("connector-request", token)
    if request is None:
        raise HTTPException(
            status_code=400, detail="This link is too old. Please connect again from your chat app."
        )
    return request


def refused_url(request: dict[str, Any]) -> str:
    return construct_redirect_uri(
        request["redirect_uri"], error="access_denied", state=request["state"]
    )


def allowed_url(request: dict[str, Any], user: User, workspace_id: int) -> str:
    code = _sign(
        "connector-code",
        {
            "jti": secrets.token_urlsafe(24),
            "sub": str(user.id),
            "workspace_id": workspace_id,
            "client_id": request["client_id"],
            "redirect_uri": request["redirect_uri"],
            "explicit": request["explicit"],
            "code_challenge": request["code_challenge"],
        },
        CODE_SECONDS,
    )
    return construct_redirect_uri(request["redirect_uri"], code=code, state=request["state"])


def _use_code(jti: str) -> bool:
    with SessionFactory() as session:
        return usage.first_use(session, f"connector-code:{jti}")


def _is_active(user_id: int) -> bool:
    with SessionFactory() as session:
        user = session.get(User, user_id)
        return user is not None and user.status == "active"


class ConnectorAuth(OAuthAuthorizationServerProvider[HotelCode, RefreshToken, AccessToken]):
    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        uris = [str(uri) for uri in client_info.redirect_uris or []]
        if not 1 <= len(uris) <= MAX_REDIRECT_URIS or not all(map(_is_safe_redirect, uris)):
            raise RegistrationError(
                "invalid_redirect_uri", "Use up to 5 https addresses, or http on localhost"
            )
        client_info.client_name = (client_info.client_name or "A chat app")[:80]
        client_info.grant_types = GRANT_TYPES
        client_info.token_endpoint_auth_method = "none"
        client_info.client_secret = None
        client_info.client_secret_expires_at = None
        client_info.client_id = _sign(
            "connector-client", {"name": client_info.client_name, "redirect_uris": uris}
        )

    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        client = _read("connector-client", client_id)
        return client and OAuthClientInformationFull(
            client_id=client_id,
            client_name=client["name"],
            redirect_uris=client["redirect_uris"],
            grant_types=GRANT_TYPES,
            token_endpoint_auth_method="none",
            scope=SCOPE,
        )

    async def authorize(
        self, client: OAuthClientInformationFull, params: AuthorizationParams
    ) -> str:
        if params.resource not in (None, RESOURCE):
            raise AuthorizeError("invalid_target", "This server only opens its own hotel")
        if not settings.web_origins:
            raise AuthorizeError("temporarily_unavailable", "The sign-in page is not set up")
        request = _sign(
            "connector-request",
            {
                "client_id": client.client_id,
                "client_name": client.client_name,
                "redirect_uri": str(params.redirect_uri),
                "explicit": params.redirect_uri_provided_explicitly,
                "code_challenge": params.code_challenge,
                "state": params.state,
            },
            REQUEST_SECONDS,
        )
        return f"{settings.web_origins[0]}/connect?{urlencode({'request': request})}"

    async def load_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: str
    ) -> HotelCode | None:
        code = _read("connector-code", authorization_code)
        return code and HotelCode(
            code=authorization_code,
            jti=code["jti"],
            subject=code["sub"],
            workspace_id=code["workspace_id"],
            client_id=code["client_id"],
            redirect_uri=code["redirect_uri"],
            redirect_uri_provided_explicitly=code["explicit"],
            code_challenge=code["code_challenge"],
            expires_at=code["exp"],
            scopes=[SCOPE],
        )

    async def exchange_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: HotelCode
    ) -> OAuthToken:
        if not await run_in_threadpool(_use_code, authorization_code.jti):
            raise TokenError("invalid_grant", "This code was already used")
        seconds = settings.jwt_expire_hours * 3600
        token = _sign(
            RESOURCE,
            {
                "sub": authorization_code.subject,
                "workspace_id": authorization_code.workspace_id,
                "client_id": authorization_code.client_id,
            },
            seconds,
        )
        return OAuthToken(access_token=token, expires_in=seconds, scope=SCOPE)

    async def load_access_token(self, token: str) -> AccessToken | None:
        claims = _read(RESOURCE, token)
        if claims is None or not await run_in_threadpool(_is_active, int(claims["sub"])):
            return None
        return AccessToken(
            token=token,
            client_id=claims["client_id"],
            scopes=[SCOPE],
            expires_at=claims["exp"],
            resource=RESOURCE,
            subject=claims["sub"],
            claims={"workspace_id": claims["workspace_id"]},
        )
