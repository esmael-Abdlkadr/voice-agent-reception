"""Runs a made-up caller against the agent and scores the call.

The caller books in a sandbox, a hidden workspace with sample rooms and
bookings, so a check never touches the real ones.
"""
from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from livekit import api
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Agent, Call, QualityRun, Reservation, User, Workspace
from app.schemas import QualityVerdict
from app.services import booking, demo
from app.services.scenarios import SCENARIOS, Outcome

RUN_TIMEOUT = timedelta(minutes=5)


async def _dispatch(room: str, metadata: str) -> None:
    async with api.LiveKitAPI(
        settings.livekit_url, settings.livekit_api_key, settings.livekit_api_secret
    ) as livekit:
        await livekit.agent_dispatch.create_dispatch(
            api.CreateAgentDispatchRequest(
                agent_name=settings.livekit_agent_name, room=room, metadata=metadata
            )
        )


def start(session: Session, agent: Agent, user: User, key: str) -> QualityRun:
    if not settings.livekit_url:
        raise HTTPException(status_code=503, detail="Calls are not configured on this server")
    scenario = SCENARIOS[key]
    code = uuid.uuid4().hex[:12]
    sandbox = Workspace(name="Sandbox", slug=demo.SANDBOX_PREFIX + code, created_by_user_id=user.id)
    session.add(sandbox)
    session.flush()
    demo.add_sample_hotel(session, sandbox)
    run = QualityRun(
        workspace_id=agent.workspace_id,
        scenario=key,
        status="running",
        checks=[],
        room=f"check{agent.workspace_id}-{code}",
        sandbox_id=sandbox.id,
    )
    session.add(run)
    session.commit()

    order = {
        "workspace_id": agent.workspace_id,
        "agent_id": agent.id,
        "check": {
            "run_id": run.id,
            "sandbox_id": sandbox.id,
            "title": scenario.title,
            "brief": scenario.caller(booking.today()),
            "claim": scenario.claim,
        },
    }
    try:
        asyncio.run(_dispatch(run.room, json.dumps(order)))
    except (api.TwirpError, OSError) as error:
        _close(session, run, "failed")
        session.commit()
        raise HTTPException(status_code=503, detail="The caller could not be started") from error
    return run


def finish(session: Session, run: QualityRun, verdict: QualityVerdict | None) -> None:
    call = session.scalars(
        select(Call).where(Call.workspace_id == run.workspace_id, Call.livekit_room_id == run.room)
    ).one_or_none()
    if call is None or verdict is None:
        _close(session, run, "failed")
        return
    scenario = SCENARIOS[run.scenario]
    bookings = list(
        session.scalars(select(Reservation).where(Reservation.workspace_id == run.sandbox_id))
    )
    outcome = Outcome(call=call, bookings=bookings, start=run.created_at.date())
    run.call_id = call.id
    run.checks = [
        *({"name": name, "passed": bool(check(outcome)), "by": "code"} for name, check in scenario.checks),
        {
            "name": scenario.claim,
            "passed": verdict.passed,
            "by": "judge",
            "reason": verdict.reason,
        },
    ]
    _close(session, run, "done")


def close_stale(session: Session, workspace_id: int) -> None:
    """A run whose worker went away must not wait forever."""
    stale = session.scalars(
        select(QualityRun).where(
            QualityRun.workspace_id == workspace_id,
            QualityRun.status == "running",
            QualityRun.created_at < datetime.now(timezone.utc) - RUN_TIMEOUT,
        )
    )
    for run in list(stale):
        _close(session, run, "failed")
    session.commit()


def _close(session: Session, run: QualityRun, status: str) -> None:
    run.status = status
    session.execute(delete(Workspace).where(Workspace.id == run.sandbox_id))
    run.sandbox_id = None
