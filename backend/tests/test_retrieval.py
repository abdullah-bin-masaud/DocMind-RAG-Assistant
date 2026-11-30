import numpy as np

from app.embeddings import LocalEmbedder, tokens
from app.llm import build_prompt, extractive
from app.retrieval import Hit, keyword_overlap


def test_local_embedder_is_normalised_and_deterministic():
    e = LocalEmbedder()
    a, b = e.embed(["solar panels on the roof", "solar panels on the roof"])
    assert np.allclose(a, b) and abs(np.linalg.norm(a) - 1) < 1e-5


def test_similar_text_scores_higher():
    e = LocalEmbedder()
    q, near, far = e.embed(["battery charging time", "the battery charging time is two hours", "lunch menu today"])
    assert q @ near > q @ far


def test_tokens_drop_stopwords():
    assert tokens("What is the leave policy?") == ["leave", "policy"]


def test_keyword_overlap():
    assert keyword_overlap("annual leave days", "20 days of annual leave") == 1.0


def test_prompt_numbers_sources_and_extractive_cites():
    hits = [Hit(1, 1, "a.pdf", 3, "The warranty lasts two years. Returns are free.", 0.9)]
    assert "[1] (a.pdf, page 3)" in build_prompt("warranty?", hits)
    assert extractive("How long is the warranty?", hits).endswith("[1]")


def test_pick_model_prefers_large_chat_models_and_skips_non_chat():
    from app.llm import pick_model
    avail = ["whisper-large-v3", "meta-llama/llama-prompt-guard-2-22m", "openai/gpt-oss-20b", "openai/gpt-oss-120b"]
    assert pick_model(avail) == "openai/gpt-oss-120b"
    assert pick_model(["whisper-large-v3", "qwen/qwen3.8-27b"]) == "qwen/qwen3.8-27b"


def test_clean_joins_pdf_line_wraps():
    from app.ingest import clean
    assert clean("must attend at least\n75 percent.\nNext line") == "must attend at least 75 percent.\nNext line"


def test_normalise_citations_and_cited_numbers():
    from app.llm import cited, normalise
    t = normalise("Worth 60 percent 【1】 and ［3］.")
    assert t == "Worth 60 percent [1] and [3]." and cited(t) == {1, 3}
