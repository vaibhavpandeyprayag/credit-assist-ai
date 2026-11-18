"""Mode `none`: no fields; image quality checks only (exactly one face, enough resolution)."""
import os
from functools import lru_cache

import cv2
import numpy as np

from app.agents.extractors.base import ExtractContext, failed_file
from app.agents.models import Check, FileResult
from app.agents.tools.reader import page_images
from app.config import settings


@lru_cache
def _face_detector() -> cv2.CascadeClassifier:
    return cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml"))


def extract(ctx: ExtractContext) -> list[FileResult]:
    results = []
    for upload in ctx.uploads:
        try:
            images = page_images(upload, dpi=settings.extraction_ocr_dpi)
            img = cv2.imdecode(np.frombuffer(images[0], np.uint8), cv2.IMREAD_GRAYSCALE) if images else None
        except Exception:
            img = None
        if img is None:
            results.append(failed_file(upload.name, "No image could be read from this file."))
            continue
        results.append(FileResult(name=upload.name, pages=1, checks=[_face_check(img), _resolution_check(img)]))
    return results


def _face_check(gray: np.ndarray) -> Check:
    side = min(gray.shape[:2])
    faces = _face_detector().detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(max(40, side // 8),) * 2)
    n = len(faces)
    detail = "1 face found" if n == 1 else "No face found" if n == 0 else f"{n} faces found"
    return Check(key="one_face", label="Exactly one face", passed=n == 1, detail=detail)


def _resolution_check(gray: np.ndarray) -> Check:
    h, w = gray.shape[:2]
    need = settings.photo_min_side_px
    return Check(key="resolution", label="Resolution", passed=min(h, w) >= need,
                 detail=f"{w} x {h} px (needs at least {need} px on the short side)")
