"""The worker's connection to the API, and the record of one call."""
from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from typing import Any

import httpx

log = logging.getLogger("voice-agent")


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower()))


class Backend:
    """API client limited to one workspace."""

    def __init__(self, base_url: str, token: str) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url, headers={"Authorization": f"Bearer {token}"}, timeout=10.0
        )
        self.workspace_id: int | None = None

    async def request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        return await self._client.request(
            method, f"/workspaces/{self.workspace_id}{path}", **kwargs
        )

    async def get(self, path: str, **kwargs: Any) -> Any:
        response = await self.request("GET", path, **kwargs)
        response.raise_for_status()
        return response.json()

    async def resolve_number(self, e164: str) -> dict[str, Any]:
        response = await self._client.get("/internal/resolve-number", params={"e164": e164})
        response.raise_for_status()
        return response.json()

    async def close(self) -> None:
        await self._client.aclose()


class CallRecord:
    """Collects the transcript and tool calls, and streams each one as it happens."""

    def __init__(self, backend: Backend, room: str, agent_id: int, caller: str) -> None:
        self._backend = backend
        self._base = {
            "agent_id": agent_id,
            "livekit_room_id": room,
            "caller_identity": caller,
            "started_at": datetime.now(timezone.utc).isoformat(),
        }
        self._room = room
        self._start = time.monotonic()
        self._turns: list[dict[str, Any]] = []
        self._tools: list[dict[str, Any]] = []
        self._pending: set[asyncio.Task[None]] = set()
        self.escalation_reason: str | None = None
        self.person_joined = False
        self.booking: dict[str, Any] | None = None

    def now_ms(self) -> int:
        return int((time.monotonic() - self._start) * 1000)

    async def open(self) -> None:
        response = await self._backend.request(
            "POST", "/calls", json={**self._base, "status": "active"}
        )
        response.raise_for_status()

    async def close(self) -> None:
        if self._pending:
            await asyncio.wait(self._pending, timeout=3)
        response = await self._backend.request(
            "POST",
            "/calls",
            json={
                **self._base,
                "ended_at": datetime.now(timezone.utc).isoformat(),
                "status": "escalated" if self.escalation_reason else "completed",
                "outcome": "person_joined" if self.person_joined else None,
                "escalation_reason": self.escalation_reason,
                "duration_ms": self.now_ms(),
                "turns": self._turns,
                "tool_calls": self._tools,
            },
        )
        log.info("Saved call %s: HTTP %s", self._room, response.status_code)

    def turn(self, role: str, text: str) -> None:
        turn = {"role": role, "text": text, "ts_ms": self.now_ms()}
        self._turns.append(turn)
        self._stream("turn", **turn)

    def was_said(self, role: str, words: str) -> bool:
        """True if this side of the call already said at least one of the words."""
        said = {word for t in self._turns if t["role"] == role for word in _words(t["text"])}
        return not said.isdisjoint(_words(words))

    def guest_answered(self, topic: str = "") -> bool:
        """True if the agent just asked a question, about the topic if given, and got a reply."""
        if not self._turns or self._turns[-1]["role"] != "user":
            return False
        asked = next((t["text"] for t in reversed(self._turns) if t["role"] == "agent"), "")
        return "?" in asked and topic in asked.lower()

    def escalate(self, reason: str) -> None:
        self.escalation_reason = reason
        self._stream("escalation", text=reason, ts_ms=self.now_ms())

    async def tool(
        self, name: str, args: dict[str, Any], action: Callable[[], Awaitable[tuple[str, dict]]]
    ) -> str:
        """Run one tool. `action` returns the text for the model and a short result to save."""
        ts_ms = self.now_ms()
        try:
            reply, result = await action()
            status = "error" if "error" in result else "success"
        except Exception as error:
            log.exception("Tool %s failed", name)
            reply = "That did not work just now. Say sorry and offer a person from the team."
            result, status = {"error": type(error).__name__}, "error"
        entry = {
            "tool_name": name,
            "ts_ms": ts_ms,
            "duration_ms": self.now_ms() - ts_ms,
            "status": status,
        }
        self._tools.append({**entry, "args_json": args, "result_json": result})
        self._stream("tool_call", **entry)
        return reply

    def _stream(self, kind: str, **fields: Any) -> None:
        task = asyncio.create_task(self._send(kind, fields))
        self._pending.add(task)
        task.add_done_callback(self._pending.discard)

    async def _send(self, kind: str, fields: dict[str, Any]) -> None:
        try:
            await self._backend.request(
                "POST",
                "/calls/stream",
                json={"livekit_room_id": self._room, "kind": kind, **fields},
            )
        except httpx.HTTPError as error:
            log.warning("Live event was not delivered: %s", type(error).__name__)
