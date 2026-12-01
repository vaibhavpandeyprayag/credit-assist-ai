"""Face match between the applicant's identity document (OVD) and PAN card.

One face is detected per document (OpenCV YuNet), aligned and embedded (OpenCV SFace), and the two
embeddings are compared by cosine similarity. There is no pass/fail threshold: the similarity, clamped
to 0..1, is reported as the confidence and the underwriter judges it.

The two ONNX models live in api/models/face (fetch them with `python -m scripts.fetch_face_models`).
When they are missing, or a document has no detectable face, the result says so and the check stays
Unknown in eligibility.
"""
from __future__ import annotations

import logging
import threading
from typing import Any

import cv2
import numpy as np
import pymupdf

from app.config import API_ROOT
from app.services import files
from app.specs import expr
from app.specs.models import DocumentSpec, ProductSpec

log = logging.getLogger(__name__)

MODELS_DIR = API_ROOT / "models" / "face"
DETECTOR_MODEL = MODELS_DIR / "face_detection_yunet_2023mar.onnx"
RECOGNIZER_MODEL = MODELS_DIR / "face_recognition_sface_2021dec.onnx"
METHOD = "OpenCV YuNet face detection + SFace embeddings (cosine similarity)"

PDF_DPI = 200  # PDF pages are rendered at this resolution before detection
MIN_SIDE = 640  # smaller images are upscaled so small card photos are still detected
MAX_SIDE = 2000  # larger images are downscaled (detection cost grows with the pixel count)
DETECT_SCORE = 0.6  # YuNet's own face/no-face cut-off; it does not judge the match

# Status values in the result.
COMPARED = "compared"
MISSING_DOCUMENT = "missing_document"
NO_FACE = "no_face"
UNAVAILABLE = "unavailable"

_lock = threading.Lock()  # the OpenCV models are not safe to share across threads
_models: tuple[Any, Any] | None = None


CHECK_TEXT = "Face match: identity document vs PAN card"
LIMIT_TEXT = "No threshold (underwriter review)"


# ---------- where the face match applies in a compiled spec ----------
def is_photo_key(key: str) -> bool:
    """The policy's photo match field (hl_photo_match_result, pl_photo_match_result, ...). Its value comes
    from this module, never from extraction or the applicant."""
    return "photo_match" in key or "face_match" in key


def photo_check_ids(spec: ProductSpec) -> set[str]:
    """Rules and cross-checks that test the photo match field."""
    ids = {c.check_id for c in spec.cross_checks if any(is_photo_key(f) for f in c.fields)}
    ids |= {r.rule_id for r in spec.rules if any(is_photo_key(k) for k in expr.names(r.condition))}
    return ids


def _doc_with(spec: ProductSpec, key_test: Any, name_words: tuple[str, ...]) -> DocumentSpec | None:
    by_field = next((d for d in spec.documents if any(key_test(f.key) for f in d.fields)), None)
    return by_field or next((d for d in spec.documents if any(w in d.name.lower() for w in name_words)), None)


def identity_and_pan(spec: ProductSpec) -> tuple[DocumentSpec | None, DocumentSpec | None]:
    """The identity document (the OVD) and the PAN document of this spec."""
    identity = _doc_with(spec, lambda k: "_ovd_" in k, ("identity",))
    pan = _doc_with(spec, lambda k: k.endswith("pan_number"), ("pan",))
    return identity, pan


def available() -> bool:
    return DETECTOR_MODEL.is_file() and RECOGNIZER_MODEL.is_file()


def _load() -> tuple[Any, Any]:
    global _models
    if _models is None:
        detector = cv2.FaceDetectorYN.create(str(DETECTOR_MODEL), "", (320, 320), DETECT_SCORE, 0.3, 5000)
        recognizer = cv2.FaceRecognizerSF.create(str(RECOGNIZER_MODEL), "")
        _models = (detector, recognizer)
    return _models


def _decode(data: bytes) -> np.ndarray | None:
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return None
    h, w = img.shape[:2]
    side = max(h, w)
    scale = MIN_SIDE / side if side < MIN_SIDE else (MAX_SIDE / side if side > MAX_SIDE else 1.0)
    if scale != 1.0:
        img = cv2.resize(img, (round(w * scale), round(h * scale)),
                         interpolation=cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA)
    return img


def page_images(record: dict[str, Any], pages: list[int] | None) -> list[tuple[int, bytes]]:
    """(page number, image bytes) for the assigned pages. PDF pages are rendered whole, so a photo on a
    page that also has a text layer is still seen."""
    data = files.data(record)
    if record.get("kind") == "image":
        return [(1, data)]
    out: list[tuple[int, bytes]] = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for index, page in enumerate(doc):
            if pages and index + 1 not in pages:
                continue
            out.append((index + 1, page.get_pixmap(dpi=PDF_DPI).tobytes("png")))
    return out


def _best_face(images: list[tuple[int, bytes]]) -> dict[str, Any] | None:
    """The largest confidently detected face across the pages, with its embedding."""
    detector, recognizer = _load()
    best: dict[str, Any] | None = None
    for page, data in images:
        img = _decode(data)
        if img is None:
            continue
        h, w = img.shape[:2]
        detector.setInputSize((w, h))
        _, faces = detector.detect(img)
        if faces is None:
            continue
        for f in faces:
            area = float(f[2] * f[3])
            if best is None or area > best["area"]:
                best = {"page": page, "area": area, "score": float(f[-1]), "image": img, "face": f}
    if best is None:
        return None
    feature = recognizer.feature(recognizer.alignCrop(best["image"], best["face"]))
    return {"page": best["page"], "detection_score": round(best["score"], 4), "feature": feature}


def _side(doc: dict[str, Any] | None, segments: list[dict[str, Any]]) -> dict[str, Any]:
    return {"doc_id": doc["doc_id"] if doc else None, "document": doc["name"] if doc else None,
            "file_name": segments[0]["file_name"] if segments else None, "page": None, "detection_score": None}


def compare(identity: tuple[dict[str, Any] | None, list[tuple[dict[str, Any], list[int]]]],
            pan: tuple[dict[str, Any] | None, list[tuple[dict[str, Any], list[int]]]]) -> dict[str, Any]:
    """Compare the face on the identity document with the face on the PAN card.

    Each argument is (document {doc_id, name}, [(file record, assigned pages), ...]).
    Returns {status, confidence, similarity, identity, pan, method, note}; confidence and similarity
    are None unless status is "compared".
    """
    id_doc, id_files = identity
    pan_doc, pan_files = pan
    result: dict[str, Any] = {
        "status": COMPARED, "confidence": None, "similarity": None, "method": METHOD, "note": "",
        "identity": _side(id_doc, [{"file_name": r["name"]} for r, _ in id_files]),
        "pan": _side(pan_doc, [{"file_name": r["name"]} for r, _ in pan_files]),
    }
    if not id_files or not pan_files:
        missing = [name for name, got in (("identity document", id_files), ("PAN card", pan_files)) if not got]
        return {**result, "status": MISSING_DOCUMENT, "note": f"No {' or '.join(missing)} uploaded to compare."}
    if not available():
        log.warning("Face match models are missing in %s", MODELS_DIR)
        return {**result, "status": UNAVAILABLE, "note": "Face matching is not set up on this server."}

    with _lock:
        found = {}
        for side, items in (("identity", id_files), ("pan", pan_files)):
            face = None
            for record, pages in items:
                face = _best_face(page_images(record, pages))
                if face:
                    result[side].update(file_name=record["name"], page=face["page"],
                                        detection_score=face["detection_score"])
                    break
            found[side] = face
        missing = [name for name, side in (("identity document", "identity"), ("PAN card", "pan"))
                   if found[side] is None]
        if missing:
            return {**result, "status": NO_FACE, "note": f"No face found on the {' or the '.join(missing)}."}
        _, recognizer = _load()
        similarity = float(recognizer.match(found["identity"]["feature"], found["pan"]["feature"],
                                            cv2.FaceRecognizerSF_FR_COSINE))
    return {**result, "similarity": round(similarity, 4), "confidence": round(min(max(similarity, 0.0), 1.0), 4)}
