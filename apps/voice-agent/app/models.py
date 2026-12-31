"""Speech and language models, each with a backup for when a free limit is reached."""
from __future__ import annotations

import os
from typing import Any

from livekit.agents import llm, tts
from livekit.plugins import cartesia, deepgram, google, openai

GROQ_URL = "https://api.groq.com/openai/v1"
DEFAULT_LLM = "openai/gpt-oss-120b"
DEFAULT_VOICE = "694f9389-aac1-45b6-b726-9d9369183238"
BACKUP_VOICE = "aura-2-thalia-en"
BACKUP_LLMS = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite")
FOREIGN_CALL = b"skip_thought_signature_validator"


class BackupGemini(google.LLM):
    """Gemini that can take over in the middle of a call.

    Gemini refuses tool calls without its own signature, so calls made by another model
    get the marker that Google documents for this case.
    """

    def chat(self, *, chat_ctx: llm.ChatContext, **kwargs: Any) -> llm.LLMStream:
        for item in chat_ctx.items:
            if item.type == "function_call":
                self._thought_signatures.setdefault(item.call_id, FOREIGN_CALL)
        return super().chat(chat_ctx=chat_ctx, **kwargs)


def speech_to_text() -> deepgram.STT:
    return deepgram.STT(model="nova-3", language="en")


def text_to_speech(voice: str) -> tts.TTS:
    return tts.FallbackAdapter(
        [cartesia.TTS(voice=voice or DEFAULT_VOICE), deepgram.TTS(model=BACKUP_VOICE)],
        max_retry_per_tts=0,
        sticky=True,
    )


def language_model(name: str) -> llm.LLM:
    name = name or DEFAULT_LLM
    models: list[llm.LLM] = [
        openai.LLM(
            model=name,
            base_url=GROQ_URL,
            api_key=os.environ["GROQ_API_KEY"],
            reasoning_effort="low" if name.startswith("openai/") else "none",
            max_completion_tokens=400,
        )
    ]
    if gemini_key := os.getenv("GEMINI_API_KEY"):
        models += [BackupGemini(model=model, api_key=gemini_key) for model in BACKUP_LLMS]
    return llm.FallbackAdapter(models, attempt_timeout=6.0, sticky=True)
