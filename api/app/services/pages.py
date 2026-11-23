"""An uploaded file as pages (reused from the existing tools/pages.py, layout.py and ocr.py).

read_pages: what the LLM sees. PDF pages with a usable text layer become laid-out text; pages without
one (scans) are rendered to PNG; image uploads are sent as they are.
read_lines: positioned lines of cells, for the bank-statement table parser (text layer, or local OCR
with RapidOCR for image pages).
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from statistics import median
from typing import Any, Literal

import pymupdf

MAX_PAGES = 20
MIN_TEXT_CHARS = 40  # fewer characters than this: treat the page as a scan
SCAN_MAX_TEXT = 300  # ...or this little text on a page mostly covered by images
SCAN_COVERAGE = 0.5
RENDER_DPI = 150
OCR_DPI = 200
SAME_LINE = 0.5  # vertical centres closer than this many word-heights share a line
COLUMN_GAP = 1.0  # a gap wider than this many word-heights starts a new cell
SPACE_GAP = 0.35

Word = tuple[float, float, float, float, str, float]  # x0, y0, x1, y1, text, confidence


class UnreadableFile(ValueError):
    """The file cannot be read into pages."""


@dataclass(frozen=True)
class PageContent:
    number: int
    source: Literal["text", "image"]
    text: str = ""
    image: bytes = b""
    mime: str = "image/png"


@dataclass
class Cell:
    x0: float
    x1: float
    text: str
    confidence: float = 1.0

    @property
    def center(self) -> float:
        return (self.x0 + self.x1) / 2


@dataclass
class Line:
    y: float
    cells: list[Cell]

    @property
    def text(self) -> str:
        return "   ".join(c.text for c in self.cells)


@dataclass
class Page:
    number: int
    source: Literal["text", "ocr"]
    lines: list[Line] = field(default_factory=list)
    confidence: float = 1.0

    @property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)


def image_mime(data: bytes) -> str:
    return "image/jpeg" if data.startswith(b"\xff\xd8\xff") else "image/png"


def _image_coverage(page: pymupdf.Page) -> float:
    area = abs(page.rect) or 1.0
    covered = sum(abs(pymupdf.Rect(info["bbox"]) & page.rect) for info in page.get_image_info())
    return min(covered / area, 1.0)


def _is_scan(page: pymupdf.Page, words: list[Any]) -> bool:
    chars = sum(len(w[4]) for w in words)
    return chars < MIN_TEXT_CHARS or (chars < SCAN_MAX_TEXT and _image_coverage(page) > SCAN_COVERAGE)


def _open(data: bytes) -> pymupdf.Document:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception:
        raise UnreadableFile("This PDF could not be opened.") from None
    if doc.needs_pass:
        doc.close()
        raise UnreadableFile("This PDF is password-protected.")
    return doc


def read_pages(data: bytes, kind: str) -> tuple[list[PageContent], int]:
    """(pages read, total pages). Raises UnreadableFile."""
    if kind == "image":
        return [PageContent(1, "image", image=data, mime=image_mime(data))], 1
    with _open(data) as doc:
        pages: list[PageContent] = []
        for index, page in enumerate(doc):
            if index >= MAX_PAGES:
                break
            words = [(w[0], w[1], w[2], w[3], w[4], 1.0) for w in page.get_text("words")]
            if _is_scan(page, words):
                pages.append(PageContent(index + 1, "image", image=page.get_pixmap(dpi=RENDER_DPI).tobytes("png")))
            else:
                pages.append(PageContent(index + 1, "text", text="\n".join(l.text for l in build_lines(words))))
        return pages, doc.page_count


def read_lines(data: bytes, kind: str, wanted: set[int] | None = None) -> list[Page]:
    """Positioned lines per page (text layer, or OCR for scans and images)."""
    if kind == "image":
        return [_ocr_page(1, data)]
    out: list[Page] = []
    with _open(data) as doc:
        for index, page in enumerate(doc):
            n = index + 1
            if index >= MAX_PAGES:
                break
            if wanted and n not in wanted:
                continue
            words = [(w[0], w[1], w[2], w[3], w[4], 1.0) for w in page.get_text("words")]
            if _is_scan(page, words):
                out.append(_ocr_page(n, page.get_pixmap(dpi=OCR_DPI).tobytes("png")))
            else:
                out.append(Page(n, "text", build_lines(words)))
    return out


MAX_PROMPT_TEXT = 60000


def content_parts(file_name: str, pages: list[PageContent], detail: str = "high") -> list[dict[str, Any]]:
    """The document as chat content parts for the LLM: each page as its text layer or as an image."""
    import base64

    parts: list[dict[str, Any]] = [{"type": "text", "text": f"DOCUMENT (file name: {file_name})"}]
    budget = MAX_PROMPT_TEXT
    for p in pages:
        if p.source == "text":
            text = p.text[: max(budget, 0)]
            budget -= len(text)
            parts.append({"type": "text", "text": f"--- page {p.number} (text layer) ---\n{text}"})
        else:
            url = f"data:{p.mime};base64,{base64.b64encode(p.image).decode()}"
            parts.append({"type": "text", "text": f"--- page {p.number} (image) ---"})
            parts.append({"type": "image_url", "image_url": {"url": url, "detail": detail}})
    parts.append({"type": "text", "text": "END OF DOCUMENT"})
    return parts


def ocr_text(page: PageContent) -> str:
    """Text of an image page read by local OCR (for checking snippets); empty if OCR is unavailable."""
    if page.source == "text":
        return page.text
    return "\n".join(line.text for line in build_lines(ocr_words(page.image)))


# ---------- layout ----------
def build_lines(words: list[Word]) -> list[Line]:
    words = [w for w in words if w[4].strip()]
    if not words:
        return []
    height = median(w[3] - w[1] for w in words) or 1.0
    words.sort(key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    rows: list[list[Word]] = []
    for w in words:
        if rows and abs((w[1] + w[3]) / 2 - _row_y(rows[-1])) <= SAME_LINE * height:
            rows[-1].append(w)
        else:
            rows.append([w])
    lines: list[Line] = []
    for row in rows:
        row.sort(key=lambda w: w[0])
        cells: list[Cell] = []
        for x0, _y0, x1, _y1, text, conf in row:
            if cells and x0 - cells[-1].x1 <= COLUMN_GAP * height:
                last = cells[-1]
                last.text += " " + text
                last.x1 = max(last.x1, x1)
                last.confidence = min(last.confidence, conf)
            else:
                cells.append(Cell(x0, x1, text, conf))
        lines.append(Line(y=_row_y(row), cells=cells))
    return lines


def _row_y(row: list[Word]) -> float:
    return sum((w[1] + w[3]) / 2 for w in row) / len(row)


# ---------- OCR (RapidOCR, local) ----------
_engine: Any = None
_lock = threading.Lock()


def _ocr_page(number: int, image: bytes) -> Page:
    words = ocr_words(image)
    conf = sum(w[5] for w in words) / len(words) if words else 0.0
    return Page(number, "ocr", build_lines(words), confidence=conf)


def ocr_words(image: bytes) -> list[Word]:
    global _engine
    try:
        with _lock:
            if _engine is None:
                from rapidocr_onnxruntime import RapidOCR
                _engine = RapidOCR()
            result, _ = _engine(image, return_word_box=True)
    except Exception:  # OCR not available: no positioned words
        return []
    words: list[Word] = []
    for item in result or []:
        box, text, score = item[0], str(item[1]), float(item[2])
        chars = item[3] if len(item) > 3 else None
        words.extend(_split_into_words(box, text, score, chars))
    return words


def _split_into_words(box: list, text: str, score: float, chars: list | None) -> list[Word]:
    y0, y1 = min(p[1] for p in box), max(p[1] for p in box)
    if not chars or len(chars) != len(text):
        return [(min(p[0] for p in box), y0, max(p[0] for p in box), y1, text, score)]
    height = (y1 - y0) or 1.0
    words: list[Word] = []
    current, start, end = "", 0.0, 0.0
    for ch, cb in zip(text, chars):
        cx0, cx1 = min(p[0] for p in cb), max(p[0] for p in cb)
        if ch.isspace() or (current and cx0 - end > SPACE_GAP * height):
            if current:
                words.append((start, y0, end, y1, current, score))
            current = ""
            if ch.isspace():
                continue
        if not current:
            start = cx0
        current += ch
        end = cx1
    if current:
        words.append((start, y0, end, y1, current, score))
    return words
