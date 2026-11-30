import pytest

from app.ingest import IngestError, chunk, clean, extract_pages


def test_text_file_is_one_page():
    assert extract_pages("notes.txt", b"Hello world.") == ["Hello world."]


def test_unsupported_type_rejected():
    with pytest.raises(IngestError):
        extract_pages("photo.png", b"...")


def test_empty_file_rejected():
    with pytest.raises(IngestError):
        extract_pages("empty.txt", b"   ")


def test_clean_joins_hyphenated_words():
    assert clean("infor-\nmation   here") == "information here"


def test_chunks_respect_size_overlap_and_pages():
    page1 = " ".join(f"Sentence number {i} is here." for i in range(60))
    pieces = chunk([page1, "Short second page."], size=200, overlap=40)
    assert all(len(p.text) <= 200 for p in pieces)
    assert pieces[-1].page == 2 and pieces[0].page == 1
    # overlap: the start of chunk 2 repeats text from the end of chunk 1
    assert pieces[1].text.split()[0] in pieces[0].text


def test_long_unbroken_text_is_hard_split():
    pieces = chunk(["x" * 1000], size=300, overlap=50)
    assert len(pieces) >= 4 and all(len(p.text) <= 300 for p in pieces)


def test_invalid_overlap():
    with pytest.raises(ValueError):
        chunk(["a"], size=100, overlap=100)
