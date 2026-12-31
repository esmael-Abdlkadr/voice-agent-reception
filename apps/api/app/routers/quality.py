"""Made-up callers that check how well the agent does its work."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Agent, QualityRun, User, Workspace
from app.schemas import QualityFinish, QualityPage, QualityRunPublic, QualityStart, ScenarioPublic
from app.services import auth_service, demo, events, quality
from app.services.scenarios import SCENARIOS

router = APIRouter(prefix="/workspaces/{workspace_id}/quality", tags=["quality"])


@router.get("", response_model=QualityPage)
def overview(
    workspace: Workspace = Depends(auth_service.require_workspace_role("admin")),
    session: Session = Depends(get_session),
) -> QualityPage:
    """Every made-up caller with its newest run."""
    quality.close_stale(session, workspace.id)
    newest = session.scalars(
        select(QualityRun)
        .where(QualityRun.workspace_id == workspace.id)
        .distinct(QualityRun.scenario)
        .order_by(QualityRun.scenario, QualityRun.id.desc())
    )
    runs = {run.scenario: QualityRunPublic.model_validate(run) for run in newest}
    return QualityPage(
        scenarios=[
            ScenarioPublic(key=key, title=s.title, about=s.about, last_run=runs.get(key))
            for key, s in SCENARIOS.items()
        ]
    )


@router.post("", response_model=QualityRunPublic, status_code=status.HTTP_201_CREATED)
def start_run(
    payload: QualityStart,
    request: Request,
    workspace: Workspace = Depends(auth_service.require_workspace_role("admin")),
    user: User = Depends(auth_service.current_user),
    session: Session = Depends(get_session),
) -> QualityRunPublic:
    if payload.scenario not in SCENARIOS:
        raise HTTPException(status_code=404, detail="There is no such caller")
    agent = session.scalars(
        select(Agent)
        .where(Agent.workspace_id == workspace.id, Agent.is_active.is_(True))
        .order_by(Agent.created_at)
        .limit(1)
    ).first()
    if agent is None:
        raise HTTPException(status_code=409, detail="This workspace has no active agent")
    quality.close_stale(session, workspace.id)
    running = session.scalar(
        select(QualityRun.id)
        .where(QualityRun.workspace_id == workspace.id, QualityRun.status == "running")
        .limit(1)
    )
    if running is not None:
        raise HTTPException(status_code=409, detail="A caller is on the line. Wait for the result.")
    demo.limit_quality_runs(session, user, request)
    return QualityRunPublic.model_validate(quality.start(session, agent, user, payload.scenario))


@router.post(
    "/{run_id}/finish",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(auth_service.require_service_key)],
)
def finish_run(
    run_id: int,
    payload: QualityFinish,
    workspace_id: int,
    session: Session = Depends(get_session),
) -> Response:
    run = session.get(QualityRun, run_id, with_for_update=True)
    if run is None or run.workspace_id != workspace_id:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.status == "running":
        quality.finish(session, run, payload.verdict)
        events.publish_quality_run(session, run)
        session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
