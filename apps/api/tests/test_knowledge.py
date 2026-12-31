from app.services.knowledge_service import _chunk_text
from app.seed import GUIDE


def test_every_topic_of_the_guide_is_its_own_passage():
    [parking] = [chunk for chunk in _chunk_text(GUIDE.read_text()) if "Self-parking" in chunk]
    assert parking.startswith("## Parking")
    assert "Pets" not in parking and "pool" not in parking


def test_a_long_text_without_headings_keeps_every_word():
    words = [f"word{n}" for n in range(300)]
    chunks = _chunk_text(" ".join(words))
    assert max(map(len, chunks)) <= 450
    assert list(dict.fromkeys(word for chunk in chunks for word in chunk.split())) == words


def test_an_empty_text_has_no_passages():
    assert _chunk_text(" \n ") == []
