"""Read an upload into pages of laid-out text.

PDF pages use their text layer. A page is OCR'd instead when it has (almost) no text, when
it is mostly a scanned image, or when OCR is forced. Image uploads are always OCR'd.
"""
from statistics import mean

import pymupdf

from app.agents.models import Page, ReadFile, Upload
from app.agents.tools.layout import build_lines
from app.agents.tools.ocr import ocr_words

SCAN_COVERAGE = 0.5  # images covering more than half the page...
SCAN_MAX_TEXT = 300  # ...with this little text means a scanned page


def read_upload(upload: Upload, *, force_ocr: bool, max_pages: int, ocr_min_chars: int, dpi: int) -> ReadFile:
    if upload.kind == "image":
        return ReadFile(upload, [ocr_page(1, upload.data)], total_pages=1)

    try:
        doc = pymupdf.open(stream=upload.data, filetype="pdf")
    except Exception:
        return ReadFile(upload, error="This PDF could not be opened.")
    with doc:
        if doc.needs_pass:
            return ReadFile(upload, error="This PDF is password-protected.")
        pages: list[Page] = []
        for index, page in enumerate(doc):
            if index >= max_pages:
                break
            words = [(w[0], w[1], w[2], w[3], w[4], 1.0) for w in page.get_text("words")]
            chars = sum(len(w[4]) for w in words)
            coverage = _image_coverage(page)
            if force_ocr or chars < ocr_min_chars or (chars < SCAN_MAX_TEXT and coverage > SCAN_COVERAGE):
                pages.append(ocr_page(index + 1, page.get_pixmap(dpi=dpi).tobytes("png")))
            else:
                pages.append(Page(index + 1, "text", build_lines(words), has_images=coverage > 0))
        return ReadFile(upload, pages, total_pages=doc.page_count)


def ocr_page(number: int, image: bytes) -> Page:
    words = ocr_words(image)
    confidence = mean(w[5] for w in words) if words else 0.0
    return Page(number, "ocr", build_lines(words), confidence=confidence)


def _image_coverage(page: pymupdf.Page) -> float:
    area = abs(page.rect) or 1.0
    covered = sum(abs(pymupdf.Rect(info["bbox"]) & page.rect) for info in page.get_image_info())
    return min(covered / area, 1.0)


def page_images(upload: Upload, *, dpi: int, max_pages: int = 1) -> list[bytes]:
    """Images to inspect (e.g. photograph checks): the largest embedded image of each page,
    or the rendered page when it has none."""
    if upload.kind == "image":
        return [upload.data]
    images: list[bytes] = []
    with pymupdf.open(stream=upload.data, filetype="pdf") as doc:
        for page in list(doc)[:max_pages]:
            embedded = sorted(page.get_images(full=True), key=lambda im: im[2] * im[3], reverse=True)
            if embedded:
                images.append(doc.extract_image(embedded[0][0])["image"])
            else:
                images.append(page.get_pixmap(dpi=dpi).tobytes("png"))
    return images
