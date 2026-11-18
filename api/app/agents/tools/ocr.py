"""Local OCR with RapidOCR. The ONNX models ship with the package, so images never leave
this machine; only the recognised text is passed on.

RapidOCR often drops the spaces between words. Character boxes restore only the clear
ones (a wide gap); the remaining spacing is left to the extraction step, which is told
that OCR text may run words together.
"""
import threading
from typing import Any

from app.agents.tools.layout import Word

SPACE_GAP = 0.35  # character gap, as a share of the text height, treated as a space

_engine: Any = None
_lock = threading.Lock()


def _get_engine() -> Any:
    global _engine
    if _engine is None:
        from rapidocr_onnxruntime import RapidOCR  # heavy import: load only when OCR is needed

        _engine = RapidOCR()
    return _engine


def ocr_words(image: bytes) -> list[Word]:
    """Words with positions and confidence, for a PNG or JPEG image."""
    with _lock:  # one recognition at a time; the engine is not documented as thread-safe
        result, _ = _get_engine()(image, return_word_box=True)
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
