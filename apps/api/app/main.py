"""FastAPI app entrypoint for the voice-AI ops console."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import (
    agents,
    auth,
    callers,
    calls,
    events,
    health,
    internal,
    knowledge,
    livekit,
    phone_numbers,
    quality,
    reservations,
    rooms,
    tools,
    users,
    workspaces,
)

app = FastAPI(title="VoiceOps API", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.web_origins,
    allow_origin_regex=None if settings.production else r"^http://(localhost|127\.0\.0\.1):\d+$",
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(workspaces.router)
app.include_router(agents.router)
app.include_router(knowledge.router)
app.include_router(tools.router)
app.include_router(phone_numbers.router)
app.include_router(reservations.router)
app.include_router(rooms.router)
app.include_router(quality.router)
app.include_router(calls.router)
app.include_router(callers.router)
app.include_router(internal.router)
app.include_router(events.router)
app.include_router(livekit.router)
