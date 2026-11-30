"""Answer generation. With an API key: a grounded LLM answer that cites sources as [1], [2]...
Without a key (or if the API fails): an extractive answer built from the best-matching sentences."""
import json
import re
import urllib.error
import urllib.request

from .config import settings
from .embeddings import tokens
from .retrieval import Hit

SYSTEM = (
    "You answer questions using ONLY the numbered sources provided. Cite every fact with its source number in "
    "square brackets, like [1] or [2][3]. If the sources do not contain the answer, say exactly: "
    "\"I could not find this in the uploaded documents.\" Be concise and factual; do not invent anything."
)


def build_prompt(question: str, hits: list[Hit]) -> str:
    blocks = [f"[{i}] ({h.filename}, page {h.page})\n{h.text}" for i, h in enumerate(hits, 1)]
    return "Sources:\n\n" + "\n\n".join(blocks) + f"\n\nQuestion: {question}\nAnswer:"


# Preferred chat models, best first. Anything matching SKIP is not a chat model (speech, safety filters...).
PREFER = [r"gpt-oss-120b", r"llama.*70b", r"qwen.*(27b|32b|72b)", r"gemini.*flash", r"gpt-oss", r"llama", r"qwen"]
SKIP = re.compile(r"whisper|guard|tts|orpheus|embed|vision-only|safeguard", re.I)
_model_cache: dict[str, str] = {}


def _request(path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(settings.llm_base_url.rstrip("/") + path,
                                 data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json", "User-Agent": "DocMind/1.0",
                                          "Authorization": f"Bearer {settings.llm_api_key}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def pick_model(available: list[str]) -> str:
    chat = [m for m in available if not SKIP.search(m)]
    for pattern in PREFER:
        for m in sorted(chat):
            if re.search(pattern, m, re.I):
                return m
    if not chat:
        raise ValueError("provider lists no chat models")
    return chat[0]


def resolve_model(refresh: bool = False) -> str:
    if settings.llm_model and not refresh:
        return settings.llm_model
    if "auto" not in _model_cache or refresh:
        _model_cache["auto"] = pick_model([m["id"] for m in _request("/models")["data"]])
    return _model_cache["auto"]


def call_llm(prompt: str) -> str:
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
    model = resolve_model()
    try:
        out = _request("/chat/completions", {"model": model, "temperature": 0.1, "max_tokens": 900, "messages": messages})
    except urllib.error.HTTPError as e:
        if e.code not in (400, 404):  # 404/400 "model not found": the model was retired, pick another once
            raise
        model = resolve_model(refresh=True)
        out = _request("/chat/completions", {"model": model, "temperature": 0.1, "max_tokens": 900, "messages": messages})
    text = normalise((out["choices"][0]["message"].get("content") or "").strip())
    if not text:
        raise ValueError("empty answer")
    return text


def normalise(text: str) -> str:
    """Models sometimes write citations as 【1】 or ［1］, or use narrow no-break spaces: make them standard."""
    text = re.sub(r"[【［]\s*(\d+)\s*[】］]", r"[\1]", text)
    return text.replace(" ", " ").replace(" ", " ").replace(" ", " ")


def cited(text: str) -> set[int]:
    return {int(n) for n in re.findall(r"\[(\d+)\]", text)}


def extractive(question: str, hits: list[Hit], max_sentences: int = 3) -> str:
    q = set(tokens(question))
    scored = []
    for i, h in enumerate(hits, 1):
        for s in re.split(r"(?<=[.!?])\s+", h.text):
            overlap = len(q & set(tokens(s)))
            if overlap and len(s) > 25:
                scored.append((overlap, -i, s.strip(), i))
    if not scored:
        return "I could not find this in the uploaded documents."
    scored.sort(reverse=True)
    picked, seen = [], set()
    for _, _, s, i in scored:
        if s not in seen:
            seen.add(s)
            picked.append(f"{s} [{i}]")
        if len(picked) == max_sentences:
            break
    return " ".join(picked)


def answer(question: str, hits: list[Hit]) -> tuple[str, str]:
    """Returns (answer_text, mode) where mode is 'llm' or 'extractive'."""
    if not hits:
        return "No documents yet. Upload a PDF, TXT or MD file first.", "none"
    if settings.llm_api_key:
        try:
            return call_llm(build_prompt(question, hits)), "llm"
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError):
            pass  # fall back below; the API being down must not break the app
    return extractive(question, hits), "extractive"
