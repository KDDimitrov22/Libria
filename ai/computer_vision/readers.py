"""Independent OCR and barcode signals."""
from functools import lru_cache
import re
from threading import Lock


@lru_cache(maxsize=1)
def _engine():
    from paddleocr import PaddleOCR

    # Paddle 3.3 on Windows cannot execute the detector's oneDNN PIR attributes.
    return PaddleOCR(lang="en", device="cpu", enable_mkldnn=False, use_doc_unwarping=False,
                     use_doc_orientation_classify=True, use_textline_orientation=True)


_lock = Lock()


def read_scored_lines(image):
    """Return accepted OCR lines with the CPU model's per-line scores."""
    with _lock:
        rows = []
        for page in _engine().predict(image):
            for line, score in zip(page["rec_texts"], page["rec_scores"]):
                if score >= 0.45 and line.strip():
                    rows.append((line.strip()[:160], float(score)))
        return rows[:40]


def read_lines(image):
    return [text for text, _ in read_scored_lines(image)]


def isbn13(value: str) -> str | None:
    value = re.sub(r"[\s-]", "", value).upper()
    if re.fullmatch(r"[0-9]{9}[0-9X]", value):
        digits = [10 if c == "X" else int(c) for c in value]
        if sum((10-i)*d for i, d in enumerate(digits)) % 11:
            return None
        value = "978" + value[:9]
        check = -sum(int(c)*(1 if i%2 == 0 else 3) for i,c in enumerate(value)) % 10
        return value + str(check)
    if re.fullmatch(r"97[89][0-9]{10}", value):
        if sum(int(c)*(1 if i%2 == 0 else 3) for i,c in enumerate(value)) % 10 == 0:
            return value
    return None


def read_barcodes(image):
    try:
        import zxingcpp
    except ImportError:
        import cv2
        detector = cv2.barcode_BarcodeDetector()
        _, values, _, _ = detector.detectAndDecodeWithType(image)
        if not any(values):
            reduced = cv2.resize(image, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
            _, values, _, _ = detector.detectAndDecodeWithType(reduced)
    else:
        values = [code.text for code in zxingcpp.read_barcodes(image)]
    return {isbn for value in values if (isbn := isbn13(value))}
