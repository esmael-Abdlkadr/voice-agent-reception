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


def _letters(text: str) -> str:
    return re.sub(r"[\W_]", "", text.casefold())


def first_json(answer: str) -> str:
    """The JSON object in a model's answer, without the words or fences around it."""
    return answer[answer.find("{") : answer.rfind("}") + 1]


class Backend:
    """API client limited to one workspace. Made-up callers book in a sandbox instead."""

    def __init__(self, base_url: str, token: str) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url, headers={"Authorization": f"Bearer {token}"}, timeout=10.0
        )
        self.workspace_id: int | None = None
        self.sandbox_id: int | None = None

    async def request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        books = path.startswith(("/rooms", "/reservations"))
        workspace_id = self.sandbox_id if books and self.sandbox_id else self.workspace_id
        return await self._client.request(method, f"/workspaces/{workspace_id}{path}", **kwargs)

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
        self.room = room
        self._start = time.monotonic()
        self._turns: list[dict[str, Any]] = []
        self._tools: list[dict[str, Any]] = []
        self._questions: list[str] = []
        self._next_question: str | None = None
        self.prices: dict[tuple[str, int, str], int] = {}
        self._pending: set[asyncio.Task[None]] = set()
        self.escalation_reason: str | None = None
        self.person_joined = False
        self.booking: dict[str, Any] | None = None
        self.known_name: str | None = None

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
        log.info("Saved call %s: HTTP %s", self.room, response.status_code)

    def turn(self, role: str, text: str) -> None:
        if role == "user":
            self._next_question = None
        turn = {"role": role, "text": text, "ts_ms": self.now_ms()}
        self._turns.append(turn)
        self._stream("turn", **turn)

    def was_said(self, role: str, words: str) -> bool:
        """True if this side of the call already said at least one of the words."""
        said = {word for t in self._turns if t["role"] == role for word in _words(t["text"])}
        return not said.isdisjoint(_words(words))

    def knows_guest(self, name: str) -> bool:
        """True if the guest said this name, or it is the name kept from an earlier call."""
        return self.was_said("user", name) or name.casefold() == (self.known_name or "").casefold()

    def transcript(self) -> str:
        speakers = {"user": "Caller", "agent": "Receptionist"}
        return "\n".join(f"{speakers[t['role']]}: {t['text']}" for t in self._turns)

    def actions(self) -> str:
        """What really happened, for a model that reads the transcript."""
        done = [
            f"{t['tool_name']}: {t['result_json']}"
            for t in self._tools
            if t["status"] == "success" and t["result_json"].keys() & {"check_in", "team_called"}
        ]
        return "\n".join(done) or "none"

    def agent_answered(self) -> bool:
        return bool(self._turns) and self._turns[-1]["role"] == "agent"

    def last_said(self, role: str) -> str:
        return next((t["text"] for t in reversed(self._turns) if t["role"] == role), "")

    def looked_up(self, topic: str) -> bool:
        """True if the agent already searched the documents for this topic."""
        return any(
            t["tool_name"] == "search_knowledge_base"
            and t["status"] == "success"
            and topic in t["args_json"]["query"].lower()
            for t in self._tools
        )

    def will_ask(self, question: str) -> None:
        """Keep the whole question, because a guest who answers early cuts it off."""
        self._questions.append(_letters(question))

    def ask_next(self, question: str) -> None:
        """The agent says exactly this next, so a model cannot claim that the work is done."""
        self._next_question = question

    def take_question(self) -> str | None:
        question, self._next_question = self._next_question, None
        return question

    def guest_answered(self, *patterns: str, early: str = "") -> bool:
        """True if the agent just asked a question that has all of this in it and got a reply.

        A guest may say yes before the question ends. Then the part they heard must have all
        of this in it, and `early` too.
        """
        if not self._turns or self._turns[-1]["role"] != "user":
            return False
        heard = self.last_said("agent")
        if "?" not in heard:
            if not any(question.startswith(_letters(heard)) for question in self._questions):
                return False
            patterns = (*patterns, early)
        return all(re.search(p, heard, re.IGNORECASE) for p in patterns)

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
                json={"livekit_room_id": self.room, "kind": kind, **fields},
            )
        except httpx.HTTPError as error:
            log.warning("Live event was not delivered: %s", type(error).__name__)
