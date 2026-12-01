"""Download the two ONNX models the identity-vs-PAN face match uses into api/models/face (idempotent).

    cd assist/api
    python -m scripts.fetch_face_models

YuNet (face detection, MIT licence) and SFace (face recognition, Apache-2.0 licence) from the OpenCV
model zoo. Each file is checked against a pinned SHA-256; a file that does not match is not kept.
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.face_match import DETECTOR_MODEL, RECOGNIZER_MODEL  # noqa: E402

ZOO = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models"
MODELS = [
    (DETECTOR_MODEL, f"{ZOO}/face_detection_yunet/face_detection_yunet_2023mar.onnx",
     "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"),
    (RECOGNIZER_MODEL, f"{ZOO}/face_recognition_sface/face_recognition_sface_2021dec.onnx",
     "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79"),
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    for path, url, digest in MODELS:
        if path.is_file() and sha256(path) == digest:
            print(f"ok       {path.name}")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        print(f"download {path.name}")
        urllib.request.urlretrieve(url, tmp)
        if sha256(tmp) != digest:
            tmp.unlink(missing_ok=True)
            raise SystemExit(f"{path.name}: checksum mismatch, file discarded")
        tmp.replace(path)
        print(f"ok       {path.name}")


if __name__ == "__main__":
    main()
