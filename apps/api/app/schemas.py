"""Pydantic request/response schemas for the HTTP API.

Kept separate from SQLAlchemy ORM models in app/models.py. ORM models are
the persistence shape; these are the wire shape.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.config import LLM_MODELS

WorkspaceRole = Literal["owner", "admin", "viewer"]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    status: str
    is_superuser: bool
    is_guest: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserPublic


class UserCreate(BaseModel):
    email: EmailStr
    name: str
    password: str
    is_superuser: bool = False


class UserUpdate(BaseModel):
    name: Optional[str] = None
    password: Optional[str] = None
    status: Optional[str] = None
    is_superuser: Optional[bool] = None


class WorkspaceSummary(BaseModel):
    """Light shape used in the sidebar + /auth/me."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    role: WorkspaceRole = Field(description="Caller's role in this workspace")


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    slug: Optional[str] = Field(
        default=None,
        max_length=64,
        description="Optional; auto-generated from name if omitted.",
    )


class WorkspaceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    slug: Optional[str] = Field(default=None, max_length=64)


class WorkspaceDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    created_at: datetime
    created_by_user_id: int


class WorkspaceMemberPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    role: WorkspaceRole
    created_at: datetime
    user_email: str
    user_name: str


class WorkspaceMemberAdd(BaseModel):
    user_id: int
    role: WorkspaceRole = "viewer"


class WorkspaceMemberUpdate(BaseModel):
    role: WorkspaceRole


class CurrentUserContext(BaseModel):
    user: UserPublic
    workspaces: list[WorkspaceSummary]


def _known_model(value: str | None) -> str | None:
    if value is not None and value not in LLM_MODELS:
        raise ValueError(f"llm_model must be one of: {', '.join(LLM_MODELS)}")
    return value


class AgentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    persona_prompt: str = Field(default="", max_length=6000)
    greeting: str = Field(default="", max_length=400)
    voice_id: str = Field(default="", max_length=128)
    voice_provider: str = Field(default="cartesia", max_length=64)
    llm_model: str = LLM_MODELS[0]
    is_active: bool = True

    _check_model = field_validator("llm_model")(_known_model)


class AgentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    persona_prompt: Optional[str] = Field(default=None, max_length=6000)
    greeting: Optional[str] = Field(default=None, max_length=400)
    voice_id: Optional[str] = Field(default=None, max_length=128)
    voice_provider: Optional[str] = Field(default=None, max_length=64)
    llm_model: Optional[str] = None
    is_active: Optional[bool] = None

    _check_model = field_validator("llm_model")(_known_model)


class AgentDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workspace_id: int
    name: str
    persona_prompt: str
    greeting: str
    voice_id: str
    voice_provider: str
    llm_model: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


KnowledgeStatus = Literal["processing", "ready", "failed"]


class KnowledgeDocPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workspace_id: int
    filename: str
    content_type: str
    size_bytes: int
    status: KnowledgeStatus
    chunk_count: int
    created_at: datetime


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=5, ge=1, le=20)


class KnowledgeSearchHit(BaseModel):
    doc_id: int
    filename: str
    chunk_idx: int
    text: str
    score: float


class KnowledgeSearchResponse(BaseModel):
    query: str
    hits: list[KnowledgeSearchHit]


class ToolCreate(BaseModel):
    name: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[a-z][a-z0-9_]*$",
        description="snake_case identifier the LLM sees as the function name",
    )
    description: str = Field(
        min_length=1,
        max_length=2000,
        description="Helps the LLM decide when to call this tool. Be concrete.",
    )
    webhook_url: str = Field(min_length=1, max_length=1024)
    auth_header: Optional[str] = Field(default=None, max_length=1024)
    schema_json: dict = Field(
        default_factory=dict,
        description="Free-form JSON describing the args/result shape. Informational for the operator only.",
    )


class ToolUpdate(BaseModel):
    name: Optional[str] = Field(
        default=None, min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9_]*$"
    )
    description: Optional[str] = Field(default=None, min_length=1, max_length=2000)
    webhook_url: Optional[str] = Field(default=None, min_length=1, max_length=1024)
    auth_header: Optional[str] = Field(default=None, max_length=1024)
    schema_json: Optional[dict] = None


class ToolDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workspace_id: int
    name: str
    description: str
    webhook_url: str
    auth_header: Optional[str]
    schema_json: dict
    created_at: datetime


class ToolTestRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)


class ToolTestResponse(BaseModel):
    status_code: int
    response_body: str
    error: Optional[str] = None
    duration_ms: int


CallStatus = Literal["active", "completed", "failed", "escalated"]
TurnRole = Literal["user", "agent"]


class CallTurnCreate(BaseModel):
    role: TurnRole
    text: str
    ts_ms: int = Field(ge=0)
    audio_ms: Optional[int] = None


class CallToolCallCreate(BaseModel):
    tool_name: str
    args_json: dict = Field(default_factory=dict)
    result_json: dict = Field(default_factory=dict)
    ts_ms: int = Field(ge=0)
    duration_ms: int = Field(ge=0, default=0)
    status: Literal["success", "error"] = "success"


class CallCreate(BaseModel):
    agent_id: Optional[int] = None
    livekit_room_id: str
    caller_identity: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    status: CallStatus = "completed"
    outcome: Optional[str] = None
    escalation_reason: Optional[str] = None
    recording_url: Optional[str] = None
    duration_ms: Optional[int] = None
    turns: list[CallTurnCreate] = Field(default_factory=list)
    tool_calls: list[CallToolCallCreate] = Field(default_factory=list)


class CallTurnPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: TurnRole
    text: str
    ts_ms: int
    audio_ms: Optional[int]


class CallToolCallPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tool_name: str
    args_json: dict
    result_json: dict
    ts_ms: int
    duration_ms: int
    status: str


class CallSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workspace_id: int
    agent_id: Optional[int]
    livekit_room_id: str
    caller_identity: str
    started_at: datetime
    ended_at: Optional[datetime]
    status: str
    outcome: Optional[str]
    escalation_reason: Optional[str]
    duration_ms: Optional[int]
    caller_name: Optional[str]
    summary: Optional[str]


class CallDetail(CallSummary):
    recording_url: Optional[str]
    turns: list[CallTurnPublic]
    tool_calls: list[CallToolCallPublic]


class CallStreamEvent(BaseModel):
    """A single live event the worker emits while a call is in progress.

    `turn` is saved at once, so a refresh in the middle of a call still shows
    the transcript. `tool_call` only goes to the live stream. `escalation`
    marks the running call as waiting for a person.
    """

    livekit_room_id: str
    kind: Literal["turn", "tool_call", "escalation"]
    ts_ms: int = Field(ge=0)
    role: Optional[TurnRole] = None
    text: Optional[str] = Field(default=None, max_length=8000)
    tool_name: Optional[str] = None
    status: Optional[Literal["success", "error"]] = None
    duration_ms: int = Field(ge=0, default=0)


class RoomToken(BaseModel):
    """Everything a browser needs to enter a call."""

    token: str
    url: str
    room: str
    identity: str
    max_seconds: Optional[int] = None


class PhoneNumberCreate(BaseModel):
    e164: str = Field(
        min_length=4,
        max_length=32,
        pattern=r"^\+[1-9]\d{1,18}$",
        description="E.164 format, e.g. +19859996931",
    )
    label: str = ""
    agent_id: Optional[int] = None


class PhoneNumberUpdate(BaseModel):
    label: Optional[str] = None
    agent_id: Optional[int] = None
    is_active: Optional[bool] = None


class PhoneNumberDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    e164: str
    label: str
    provider: str
    workspace_id: int
    agent_id: Optional[int]
    is_active: bool
    created_at: datetime


class ResolvedNumber(BaseModel):
    """What the worker gets back when it resolves a dialed number — enough
    to run the call without an operator session."""

    workspace_id: int
    agent_id: int
    agent: AgentDetail


class ReservationCreate(BaseModel):
    guest_name: str = Field(min_length=1, max_length=255)
    guest_phone: Optional[str] = Field(default=None, max_length=32)
    check_in: date
    check_out: date
    room_type: str = Field(default="", max_length=128)
    num_guests: int = Field(default=1, ge=1, le=20)
    notes: str = Field(default="", max_length=1000)
    call_id: Optional[int] = None


class ReservationFind(BaseModel):
    guest_name: str = Field(min_length=1, max_length=255)
    check_in: date


class ReservationStay(BaseModel):
    check_in: date
    check_out: date
    room_type: str = Field(min_length=1, max_length=128)
    num_guests: int = Field(ge=1, le=20)


class ReservationUpdate(BaseModel):
    status: Optional[Literal["requested", "confirmed", "cancelled"]] = None


class ReservationPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workspace_id: int
    guest_name: str
    guest_phone: Optional[str]
    check_in: date
    check_out: date
    room_type: str
    num_guests: int
    notes: str
    status: str
    call_id: Optional[int]
    created_at: datetime


class RoomTypeInput(BaseModel):
    id: Optional[int] = None
    name: str = Field(min_length=1, max_length=128)
    total: int = Field(ge=0, le=1000)
    max_guests: int = Field(ge=1, le=20)
    nightly_rate: int = Field(ge=0, le=100_000)


class RoomTypePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    total: int
    max_guests: int
    nightly_rate: int


class BoardRow(RoomTypePublic):
    free: list[int]


class RoomBoard(BaseModel):
    days: list[date]
    rooms: list[BoardRow]


class StayDates(BaseModel):
    check_in: date
    check_out: date


class RoomOffer(BaseModel):
    room_type: str
    free: int
    max_guests: int
    nightly_rate: int
    total_price: int
    other_dates: list[StayDates]


class CallerRecall(BaseModel):
    phone: Optional[str] = Field(default=None, max_length=32)


class CallMemory(BaseModel):
    livekit_room_id: str = Field(max_length=255)
    phone: Optional[str] = Field(default=None, max_length=32)
    name: Optional[str] = Field(default=None, max_length=255)
    summary: str = Field(min_length=1, max_length=1000)
    notes: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(max_length=5)


class CallerPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: Optional[str]
    phone: Optional[str]
    notes: list[str]
    last_summary: str
    call_count: int
    last_call_at: datetime


class QualityStart(BaseModel):
    scenario: str = Field(max_length=64)


class QualityVerdict(BaseModel):
    passed: bool
    reason: str = Field(max_length=500)


class QualityFinish(BaseModel):
    verdict: Optional[QualityVerdict] = None


class QualityCheck(BaseModel):
    name: str
    passed: bool
    by: Literal["code", "judge"]
    reason: Optional[str] = None


class QualityRunPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    scenario: str
    status: Literal["running", "done", "failed"]
    checks: list[QualityCheck]
    call_id: Optional[int]
    created_at: datetime


class ScenarioPublic(BaseModel):
    key: str
    title: str
    about: str
    last_run: Optional[QualityRunPublic]


class QualityPage(BaseModel):
    scenarios: list[ScenarioPublic]


class ConnectorRequest(BaseModel):
    request: str = Field(max_length=8000)


class ConnectorRequestInfo(BaseModel):
    client_name: str
    returns_to: str
    refuse_url: str


class ConnectorConsent(ConnectorRequest):
    workspace_id: int


class ConnectorAnswer(BaseModel):
    redirect_url: str
