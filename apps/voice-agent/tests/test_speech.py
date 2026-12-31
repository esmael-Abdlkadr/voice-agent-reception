import asyncio

import pytest

from app.speech import without_markup


def spoken(*pieces):
    async def source():
        for piece in pieces:
            yield piece

    async def collect():
        return "".join([piece async for piece in without_markup(source())])

    return asyncio.run(collect())


def test_plain_speech_is_unchanged():
    assert spoken("Parking costs ", "twenty-four dollars ", "a night.") == (
        "Parking costs twenty-four dollars a night."
    )


def test_a_price_comparison_is_not_mistaken_for_markup():
    assert spoken("Stays < 3 nights cost more.") == "Stays < 3 nights cost more."


@pytest.mark.parametrize("markup", ["<function=search>{}", "<tool_call>{}", "<|python_tag|>x"])
def test_markup_is_never_spoken(markup):
    assert spoken("Let me check that for you. ", markup) == "Let me check that for you. "


def test_markup_split_over_two_pieces_is_found():
    assert spoken("One moment please. <func", "tion=search>{}") == "One moment please. "


def test_caller_still_hears_something_when_there_is_only_markup():
    assert spoken("<function=search>{}") == "I'm sorry, could you say that again?"
