"""Keeps tool-call markup that a model writes as plain text out of the caller's ear."""
from __future__ import annotations

import re
from collections.abc import AsyncIterable, AsyncIterator

_MARKUP = re.compile(r"<\s*\|?\s*(function|tool_call|python)", re.IGNORECASE)
_TAIL = 16
_FALLBACK = "I'm sorry, could you say that again?"


async def without_markup(text: AsyncIterable[str]) -> AsyncIterator[str]:
    """Pass text through and drop everything after the first markup.

    A short tail is held back, so markup split over two pieces is still found.
    """
    held = ""
    spoke = False
    async for piece in text:
        held += piece
        if match := _MARKUP.search(held):
            clean = held[: match.start()]
            if clean.strip():
                yield clean
            elif not spoke:
                yield _FALLBACK
            return
        if len(held) > _TAIL:
            spoke = spoke or bool(held[:-_TAIL].strip())
            yield held[:-_TAIL]
            held = held[-_TAIL:]
    if held:
        yield held
