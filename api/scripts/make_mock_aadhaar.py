"""Generate a mock Aadhaar card image for testing the document extraction pipeline.

The output is clearly watermarked as a SPECIMEN and deliberately omits official
emblems/logos, so it can't be mistaken for a genuine identity document.

Usage:
    python -m scripts.make_mock_aadhaar
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path(__file__).resolve().parent.parent / "samples"
OUT_FILE = OUT_DIR / "mock_aadhaar_aadarsh.png"

CARD = {
    "name": "Aadarsh",
    "dob": "19/10/2000",
    "address": ["Lotus CP,", "Boriwali"],
    "number": "1234 1234 9786",
}

W, H = 1012, 638  # ~ID-1 card ratio at 300 dpi
SAFFRON, GREEN, NAVY, GREY = "#F4A23C", "#2E8B3E", "#1F2A44", "#555555"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "arialbd.ttf" if bold else "arial.ttf"
    for path in (Path("C:/Windows/Fonts") / name, Path(name)):
        try:
            return ImageFont.truetype(str(path), size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def watermark(base: Image.Image) -> Image.Image:
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text((W // 2, H // 2), "SPECIMEN - MOCK", font=font(96, bold=True),
           fill=(200, 30, 30, 55), anchor="mm")
    layer = layer.rotate(20, center=(W // 2, H // 2))
    return Image.alpha_composite(base, layer)


def main() -> None:
    img = Image.new("RGBA", (W, H), "white")
    d = ImageDraw.Draw(img)

    # Header bands (tricolour-style stripes, no emblem)
    d.rectangle([0, 0, W, 70], fill=SAFFRON)
    d.rectangle([0, 70, W, 78], fill="white")
    d.rectangle([0, 78, W, 86], fill=GREEN)
    d.text((W // 2, 36), "MOCK IDENTITY CARD (TEST DATA)", font=font(34, bold=True),
           fill="white", anchor="mm")
    d.text((W // 2, 112), "Not issued by UIDAI - for software testing only",
           font=font(20), fill=GREY, anchor="mm")

    # Photo placeholder
    px, py, pw, ph = 50, 150, 220, 270
    d.rectangle([px, py, px + pw, py + ph], outline=GREY, width=3, fill="#EEF1F5")
    d.ellipse([px + 60, py + 40, px + 160, py + 140], fill="#C5CBD6")
    d.pieslice([px + 25, py + 150, px + 195, py + 330], 180, 360, fill="#C5CBD6")
    d.text((px + pw // 2, py + ph + 18), "PHOTO", font=font(18), fill=GREY, anchor="mm")

    # Details
    x, y = 310, 160
    label, value = font(22), font(30, bold=True)
    rows = [("Name", CARD["name"]), ("DOB", CARD["dob"])]
    for k, v in rows:
        d.text((x, y), f"{k}:", font=label, fill=GREY)
        d.text((x + 110, y - 4), v, font=value, fill=NAVY)
        y += 55
    d.text((x, y), "Address:", font=label, fill=GREY)
    for line in CARD["address"]:
        d.text((x + 110, y - 4), line, font=value, fill=NAVY)
        y += 42

    # Number
    d.text((W // 2, 520), CARD["number"], font=font(56, bold=True), fill="black", anchor="mm")

    # Footer
    d.rectangle([0, H - 50, W, H - 44], fill=SAFFRON)
    d.rectangle([0, H - 44, W, H], fill=GREEN)
    d.text((W // 2, H - 22), "SPECIMEN - NOT A VALID DOCUMENT", font=font(22, bold=True),
           fill="white", anchor="mm")
    d.rectangle([0, 0, W - 1, H - 1], outline=GREY, width=2)

    img = watermark(img).convert("RGB")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    img.save(OUT_FILE, dpi=(300, 300))
    print(f"Wrote {OUT_FILE}")


if __name__ == "__main__":
    main()
