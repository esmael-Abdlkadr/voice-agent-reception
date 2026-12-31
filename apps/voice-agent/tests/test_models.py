import asyncio

from livekit.agents import llm

from app.models import FOREIGN_CALL, BackupGemini


def test_the_backup_model_accepts_tool_calls_of_another_model():
    context = llm.ChatContext(
        [llm.FunctionCall(call_id=call_id, name="check_rooms", arguments="{}") for call_id in "ab"]
    )
    backup = BackupGemini(model="gemini-3.5-flash-lite", api_key="test")
    backup._thought_signatures["b"] = b"its own"

    async def open_stream():
        await backup.chat(chat_ctx=context).aclose()

    asyncio.run(open_stream())
    assert backup._thought_signatures == {"a": FOREIGN_CALL, "b": b"its own"}
