"""Daily counters that keep the public demo inside its free allowance."""
from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timezone

from fastapi import HTTPException, Request
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import settings
from app.models import UsageCounter


def visitor_key(request: Request) -> str:
    address = request.headers.get("x-real-ip") or (request.client.host if request.client else "")
    digest = hmac.new(settings.jwt_secret.encode(), address.encode(), hashlib.sha256)
    return digest.hexdigest()[:24]


def _increment(session: Session, key: str) -> int:
    statement = (
        insert(UsageCounter)
        .values(day=datetime.now(timezone.utc).date(), key=key, count=1)
        .on_conflict_do_update(
            index_elements=["day", "key"], set_={"count": UsageCounter.count + 1}
        )
        .returning(UsageCounter.count)
    )
    count = session.execute(statement).scalar_one()
    session.commit()
    return count


def first_use(session: Session, key: str) -> bool:
    return _increment(session, key) == 1


def take(
    session: Session, action: str, visitor: str, per_visitor: int, per_day: int, label: str
) -> None:
    if _increment(session, f"{action}:{visitor}") > per_visitor:
        raise HTTPException(
            status_code=429,
            detail=f"You have used today's {per_visitor} {label} in this demo. Please come back tomorrow.",
        )
    if _increment(session, f"{action}:all") > per_day:
        raise HTTPException(
            status_code=429,
            detail=f"The demo has used all its {label} for today. Please come back tomorrow.",
        )
