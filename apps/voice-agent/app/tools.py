"""What the receptionist can do during a call."""
from __future__ import annotations

from typing import Any

import httpx
from livekit.agents import FunctionTool, function_tool

from app.backend import Backend, CallRecord


def build_tools(
    backend: Backend, record: CallRecord, webhooks: list[dict[str, Any]], caller_phone: str | None
) -> list[FunctionTool]:
    @function_tool
    async def search_knowledge_base(query: str) -> str:
        """Search the company's documents. Use it for every question about the company, its
        services, prices, opening hours or rules.

        Args:
            query: What to look for, in a few words.
        """

        async def search() -> tuple[str, dict]:
            response = await backend.request(
                "POST", "/knowledge/search", json={"query": query, "limit": 3}
            )
            response.raise_for_status()
            hits = response.json()["hits"]
            if not hits:
                return "Nothing was found in the documents.", {"hit_count": 0}
            passages = "\n---\n".join(hit["text"] for hit in hits)
            return passages, {"hit_count": len(hits), "files": sorted({h["filename"] for h in hits})}

        return await record.tool("search_knowledge_base", {"query": query}, search)

    @function_tool
    async def escalate_to_human(reason: str) -> str:
        """Call a person from the team to this line. Use it when the caller asks for a person,
        is upset, or needs something you cannot do.

        Args:
            reason: One short sentence that tells the team what the caller needs.
        """

        async def escalate() -> tuple[str, dict]:
            record.escalate(reason)
            return (
                "The team was asked to join this call, but nobody has joined yet. Tell the caller "
                "you asked the team to join, and ask for a phone number or email in case nobody can.",
                {"team_called": True},
            )

        return await record.tool("escalate_to_human", {"reason": reason}, escalate)

    @function_tool
    async def create_reservation(
        guest_name: str, check_in: str, check_out: str, room_type: str, num_guests: int
    ) -> str:
        """Save a room request. Use it only after you repeated all the details and the guest
        said yes.

        Args:
            guest_name: Full name for the booking.
            check_in: First night, as YYYY-MM-DD.
            check_out: Day of leaving, as YYYY-MM-DD.
            room_type: The room the guest chose.
            num_guests: How many people will stay.
        """
        details = {
            "guest_name": guest_name,
            "check_in": check_in,
            "check_out": check_out,
            "room_type": room_type,
            "num_guests": num_guests,
        }

        async def create() -> tuple[str, dict]:
            if not record.was_said("user", guest_name):
                return "The guest has not given a name yet. Ask for it.", {"error": "no_name"}
            if not record.was_said("agent", guest_name):
                return (
                    "Not saved yet. First repeat the name, dates, room and number of guests, "
                    "and wait for the guest to say yes.",
                    {"error": "not_confirmed"},
                )
            response = await backend.request(
                "POST", "/reservations", json={**details, "guest_phone": caller_phone}
            )
            if response.status_code == 422:
                return "Those details are not valid. Check the dates with the guest.", {
                    "error": "invalid_details"
                }
            response.raise_for_status()
            return "Saved. The front desk will confirm it.", {"reservation_id": response.json()["id"]}

        return await record.tool("create_reservation", details, create)

    @function_tool
    async def look_up_reservation(guest_name: str) -> str:
        """Find a guest's bookings by name.

        Args:
            guest_name: The name the booking is under.
        """

        async def look_up() -> tuple[str, dict]:
            bookings = await backend.get("/reservations/lookup", params={"name": guest_name})
            if not bookings:
                return "No booking was found under that name.", {"match_count": 0}
            lines = [
                f"{b['room_type'] or 'Room'} from {b['check_in']} to {b['check_out']} for "
                f"{b['num_guests']} guests, status {b['status']}"
                for b in bookings[:3]
            ]
            return "\n".join(lines), {"match_count": len(bookings)}

        return await record.tool("look_up_reservation", {"guest_name": guest_name}, look_up)

    return [
        search_knowledge_base,
        escalate_to_human,
        create_reservation,
        look_up_reservation,
        *(_webhook_tool(webhook, record) for webhook in webhooks),
    ]


def _webhook_tool(config: dict[str, Any], record: CallRecord) -> FunctionTool:
    headers = {"Authorization": config["auth_header"]} if config.get("auth_header") else {}

    @function_tool(name=config["name"], description=config["description"])
    async def call_webhook(query: str) -> str:
        async def call() -> tuple[str, dict]:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    config["webhook_url"], json={"query": query}, headers=headers
                )
            response.raise_for_status()
            return response.text[:2000], {
                "status_code": response.status_code,
                "body_preview": response.text[:200],
            }

        return await record.tool(config["name"], {"query": query}, call)

    return call_webhook
