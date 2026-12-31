"""Live events for the dashboard, stored in Postgres.

Rows instead of an in-memory queue, so any API process can publish and any
other can stream. A client that reconnects continues after the last id it saw.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import SessionFactory
from app.models import Call, LiveEvent, QualityRun, Reservation
from app.schemas import CallSummary, QualityRunPublic


def publish(session: Session, call: Call, kind: str, data: dict[str, Any]) -> None:
    session.add(
        LiveEvent(
            workspace_id=call.workspace_id,
            owner_user_id=call.owner_user_id,
            payload={
                "type": kind,
                "workspace_id": call.workspace_id,
                "call_id": call.id,
                "data": data,
            },
        )
    )


def publish_call(session: Session, call: Call) -> None:
    publish(session, call, "call", CallSummary.model_validate(call).model_dump(mode="json"))


def publish_reservation(session: Session, reservation: Reservation, data: dict[str, Any]) -> None:
    session.add(
        LiveEvent(
            workspace_id=reservation.workspace_id,
            owner_user_id=reservation.owner_user_id,
            payload={
                "type": "reservation",
                "workspace_id": reservation.workspace_id,
                "data": data,
            },
        )
    )


def publish_quality_run(session: Session, run: QualityRun) -> None:
    session.add(
        LiveEvent(
            workspace_id=run.workspace_id,
            payload={
                "type": "quality_run",
                "workspace_id": run.workspace_id,
                "data": QualityRunPublic.model_validate(run).model_dump(mode="json"),
            },
        )
    )


def latest_id() -> int:
    with SessionFactory() as session:
        return session.scalar(select(func.max(LiveEvent.id))) or 0


def events_after(cursor: int, workspace_ids: set[int]) -> list[LiveEvent]:
    with SessionFactory() as session:
        return list(
            session.scalars(
                select(LiveEvent)
                .where(LiveEvent.id > cursor, LiveEvent.workspace_id.in_(workspace_ids))
                .order_by(LiveEvent.id)
                .limit(100)
            )
        )
