"""Set up a new database: `python -m app.seed [--demo]`.

Creates the first administrator from SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD.
With --demo it also creates the made-up hotel workspace that guests copy.
Safe to run again.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import LLM_MODELS, settings
from app.db import SessionFactory
from app.models import Agent, KnowledgeDoc, Reservation, User, Workspace
from app.services import auth_service, knowledge_service
from app.services.demo import TEMPLATE_SLUG

GUIDE = Path(__file__).parent / "demo_data" / "grand-plaza-hotel-guide.md"

PERSONA = """You are Maya, the receptionist of The Grand Plaza Hotel, on a phone call.

Speak in one or two short, friendly sentences. Say prices and times the way people say them aloud. Never use lists, symbols or formatting.

For any question about the hotel, call search_knowledge_base first and answer only from what it returns. If the answer is not there, say you do not have that information and offer a person from the team. Never guess a price, a rule or a free room.

Call escalate_to_human when the guest asks for a person, is upset, or needs something you cannot do."""

GREETING = "Thank you for calling The Grand Plaza Hotel, this is Maya. How can I help you today?"


def seed_admin(session: Session) -> User:
    admin = session.scalars(select(User).where(User.is_superuser.is_(True))).first()
    if admin is not None:
        return admin
    if not settings.seed_admin_password:
        raise SystemExit("Set SEED_ADMIN_PASSWORD to create the first administrator")
    admin = User(
        email=settings.seed_admin_email.lower(),
        name="VoiceOps Admin",
        password_hash=auth_service.hash_password(settings.seed_admin_password),
        is_superuser=True,
    )
    session.add(admin)
    session.commit()
    return admin


def seed_demo(session: Session, admin: User) -> None:
    if session.scalars(select(Workspace).where(Workspace.slug == TEMPLATE_SLUG)).first():
        return
    workspace = Workspace(
        name="The Grand Plaza Hotel", slug=TEMPLATE_SLUG, created_by_user_id=admin.id
    )
    session.add(workspace)
    session.flush()
    session.add(
        Agent(
            workspace_id=workspace.id,
            name="Maya, front desk",
            persona_prompt=PERSONA,
            greeting=GREETING,
            llm_model=LLM_MODELS[0],
        )
    )
    today = date.today()
    session.add_all(
        Reservation(
            workspace_id=workspace.id,
            guest_name=name,
            check_in=today + timedelta(days=start),
            check_out=today + timedelta(days=start + nights),
            room_type=room,
            num_guests=guests,
            notes="Sample booking",
            status=status,
        )
        for name, start, nights, room, guests, status in (
            ("Anna Miller", 12, 3, "Deluxe King", 2, "confirmed"),
            ("David Brown", 20, 2, "Twin Double", 4, "requested"),
        )
    )
    content = GUIDE.read_bytes()
    doc = KnowledgeDoc(
        workspace_id=workspace.id,
        filename=GUIDE.name,
        content_type="text/markdown",
        size_bytes=len(content),
    )
    session.add(doc)
    session.commit()
    knowledge_service.ingest(session, doc, content)
    if doc.status != "ready":
        raise SystemExit("The hotel guide could not be indexed; check GEMINI_API_KEY")


def main() -> None:
    with SessionFactory() as session:
        admin = seed_admin(session)
        if "--demo" in sys.argv:
            seed_demo(session, admin)
    print("Database is ready")


if __name__ == "__main__":
    main()
