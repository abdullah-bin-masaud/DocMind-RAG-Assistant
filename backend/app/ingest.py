"""Turn an uploaded file into clean page texts, then into overlapping chunks for retrieval."""
import io
import re
from dataclasses import dataclass

from pypdf import PdfReader

SUPPORTED = {".pdf", ".txt", ".md"}


class IngestError(ValueError):
    pass


@dataclass
class Piece:
    page: int
    text: str


def extract_pages(filename: str, data: bytes) -> list[str]:
    """Return the text of each page (plain-text files count as one page)."""
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    if ext not in SUPPORTED:
        raise IngestError(f"Unsupported file type '{ext or filename}'. Upload a PDF, TXT or MD file.")
    if ext == ".pdf":
        try:
            pages = [(p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages]
        except Exception as e:  # pypdf raises many error types for broken files
            raise IngestError(f"Could not read the PDF: {e}") from e
    else:
        pages = [data.decode("utf-8", errors="replace")]
    pages = [clean(p) for p in pages]
    if not any(pages):
        raise IngestError("No text found. Scanned PDFs (images only) need OCR first.")
    return pages


def clean(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)      # join words hyphenated across lines
    text = re.sub(r"(?<![.!?:\n])\n(?!\n)", " ", text)  # PDF line wraps inside a paragraph -> spaces
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk(pages: list[str], size: int = 900, overlap: int = 150) -> list[Piece]:
    """Split pages into ~`size`-character chunks on sentence boundaries. Consecutive chunks share ~`overlap`
    characters so an answer that crosses a boundary is still retrievable. Each chunk keeps its page number."""
    if not 0 <= overlap < size:
        raise ValueError("overlap must be >= 0 and smaller than size")
    out: list[Piece] = []
    for page_no, text in enumerate(pages, start=1):
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n{2,}", text) if s.strip()]
        buf = ""
        for s in sentences:
            while len(s) > size:  # very long "sentence" (tables, code): hard split
                if buf:
                    out.append(Piece(page_no, buf))
                    buf = ""
                out.append(Piece(page_no, s[:size]))
                s = s[size - overlap:]
            if buf and len(buf) + len(s) + 1 > size:
                out.append(Piece(page_no, buf))
                tail = buf[-overlap:] if overlap else ""
                buf = tail.split(" ", 1)[-1] if " " in tail else tail
            buf = f"{buf} {s}".strip()
        if buf:
            out.append(Piece(page_no, buf))
    return out
