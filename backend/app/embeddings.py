"""Text -> vector. Two interchangeable embedders:

* LocalEmbedder  - feature hashing of words + word bigrams (TF, sublinear, L2-normalised). No download, no key,
                   deterministic. Good for exact-term questions; it is the offline default and is used in tests.
* GeminiEmbedder - Google's free embedding API (semantic: matches meaning, not just words).

Each document remembers which embedder produced its vectors, so a query is always compared with vectors
from the same embedder.
"""
import hashlib
import json
import math
import re
import urllib.request

import numpy as np

from .config import settings

TOKEN = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
STOP = set("a an the and or of to in on for is are was were be been with by as at it this that from which "
           "what who how when where why do does did can could should would will may not no".split())


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]


class LocalEmbedder:
    name = "local-hash-1024"
    dim = 1024

    def _vec(self, text: str) -> np.ndarray:
        v = np.zeros(self.dim, dtype=np.float32)
        toks = tokens(text)
        feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
        counts: dict[str, int] = {}
        for f in feats:
            counts[f] = counts.get(f, 0) + 1
        for f, c in counts.items():
            h = int.from_bytes(hashlib.md5(f.encode()).digest()[:8], "little")
            sign = 1.0 if (h >> 63) & 1 else -1.0
            v[h % self.dim] += sign * (1 + math.log(c))
        n = np.linalg.norm(v)
        return v / n if n else v

    def embed(self, texts: list[str]) -> np.ndarray:
        return np.stack([self._vec(t) for t in texts]) if texts else np.zeros((0, self.dim), np.float32)


class GeminiEmbedder:
    name = "gemini-embedding-001"
    URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:batchEmbedContents?key={}"

    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required for EMBEDDER=gemini")
        self.key = api_key

    def embed(self, texts: list[str]) -> np.ndarray:
        out = []
        for i in range(0, len(texts), 90):  # API batch limit is 100
            body = {"requests": [{"model": "models/gemini-embedding-001", "content": {"parts": [{"text": t}]},
                                  "outputDimensionality": 768} for t in texts[i:i + 90]]}
            req = urllib.request.Request(self.URL.format(self.key), data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                out += [e["values"] for e in json.loads(r.read())["embeddings"]]
        m = np.asarray(out, dtype=np.float32)
        return m / np.clip(np.linalg.norm(m, axis=1, keepdims=True), 1e-9, None)


def get_embedder(name: str | None = None):
    name = (name or settings.embedder).lower()
    if name.startswith("gemini"):
        return GeminiEmbedder(settings.gemini_api_key)
    return LocalEmbedder()
