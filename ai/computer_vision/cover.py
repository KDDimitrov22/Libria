"""Validate headers before decoding untrusted cover photos."""
from io import BytesIO

import numpy as np
from PIL import Image, ImageOps

MAX_BYTES = 8 * 1024 * 1024


def prepare(data: bytes):
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Choose a JPEG or PNG of at most 8 MiB.")
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG")) as header:
            w, h = header.size
            if min(w, h) < 64 or max(w, h) > 8000 or w * h > 16_000_000:
                raise ValueError("Use a cover between 64 pixels per side and 16 megapixels.")
            if getattr(header, "n_frames", 1) != 1:
                raise ValueError("Choose a single photograph.")
            header.verify()
        with Image.open(BytesIO(data)) as original:
            oriented = ImageOps.exif_transpose(original).convert("RGB")
            oriented.thumbnail((1800, 1800))
            bgr = np.ascontiguousarray(np.asarray(oriented)[:, :, ::-1])
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("The file could not be decoded as a JPEG or PNG.") from exc
    import cv2

    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    enhanced = cv2.createCLAHE(clipLimit=2.0).apply(gray)
    return bgr, cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)
