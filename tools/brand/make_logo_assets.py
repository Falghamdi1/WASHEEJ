"""Cut the official WASHEEJ logo out of the brand sheet. The artwork is not redrawn, recoloured or reshaped: each asset
is a crop of the sheet with its light background made transparent.

  python tools/brand/make_logo_assets.py          # reads assets/brand/washeej_brand_sheet.jpg, writes web/public/brand/

The background is the sheet's smooth light grey, estimated from the pixels around each crop. A pixel's opacity comes from
how far it is from that background, and its colour is un-mixed from it, so putting an asset back on the sheet's grey
reproduces the original pixels. The soft drop shadow under the large mark is left out.
The source is a JPEG presentation sheet: ask the designer for vector files before using the logo in print or large sizes.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SHEET = ROOT / "assets" / "brand" / "washeej_brand_sheet.jpg"
OUT = ROOT / "web" / "public" / "brand"
# left, top, right, bottom on the 1408 x 768 sheet
CROPS = {"mark": (492, 96, 752, 325), "wordmark": (284, 344, 968, 444)}
# areas of a crop that hold the sheet's drop shadow and no artwork (left, top, right, bottom inside the crop)
CLEAR = {"wordmark": (0, 0, 500, 9)}
LOW, HIGH = 15.0, 46.0          # colour distance from the background: below LOW clear, above HIGH solid


def cut(box: tuple[int, int, int, int], clear: tuple[int, int, int, int] | None = None) -> Image.Image:
    sheet = np.asarray(Image.open(SHEET).convert("RGB"), dtype=np.float64)
    left, top, right, bottom = box
    crop = sheet[top:bottom, left:right]
    h, w = crop.shape[:2]
    # fit a plane to a thin frame around the crop (the background there is a gentle gradient)
    frame = np.zeros((h, w), bool)
    frame[:3, :] = frame[-3:, :] = frame[:, :3] = frame[:, -3:] = True
    yy, xx = np.mgrid[0:h, 0:w]
    design = np.stack([np.ones(h * w), xx.ravel(), yy.ravel()], axis=1)
    clean = frame.ravel() & (crop.sum(axis=2).ravel() > 3 * 205)          # ignore frame pixels that touch artwork
    bg = np.stack([design @ np.linalg.lstsq(design[clean], crop[..., c].ravel()[clean], rcond=None)[0] for c in range(3)], axis=1)
    bg = bg.reshape(h, w, 3)
    distance = np.sqrt(((crop - bg) ** 2).sum(axis=2))
    alpha = np.clip((distance - LOW) / (HIGH - LOW), 0.0, 1.0)
    alpha[alpha < 0.08] = 0                                              # JPEG noise in the background
    if clear:
        alpha[clear[1]:clear[3], clear[0]:clear[2]] = 0
    colour = np.where(alpha[..., None] > 0.02, (crop - (1 - alpha[..., None]) * bg) / np.maximum(alpha[..., None], 0.02), 0)
    rgba = np.dstack([np.clip(colour, 0, 255), alpha * 255]).round().astype(np.uint8)
    image = Image.fromarray(rgba, "RGBA")
    solid = image.getchannel("A").point(lambda a: 255 if a > 24 else 0).getbbox()
    pad = 3
    return image.crop((max(solid[0] - pad, 0), max(solid[1] - pad, 0), min(solid[2] + pad, w), min(solid[3] + pad, h)))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, box in CROPS.items():
        image = cut(box, CLEAR.get(name))
        image.save(OUT / f"washeej-{name}.png", optimize=True)
        print(name, image.size)
    mark = Image.open(OUT / "washeej-mark.png")
    side = max(mark.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(mark, ((side - mark.width) // 2, (side - mark.height) // 2))
    square.resize((180, 180), Image.LANCZOS).save(OUT / "washeej-icon-180.png", optimize=True)
    square.resize((48, 48), Image.LANCZOS).save(OUT / "washeej-icon-48.png", optimize=True)


if __name__ == "__main__":
    main()
