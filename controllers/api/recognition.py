from flask import abort, g, request, url_for

from controllers.api import api
from controllers.api.contracts import body, integer
from services import recognition_service


def result(scan):
    return dict(id=scan.id, ocr_text=scan.ocr_text, candidates=scan.candidates or [],
                confirmed=scan.is_confirmed, matched_book_id=scan.matched_book_id,
                confidence=scan.confidence)


@api.post("/recognitions")
def recognize():
    if request.mimetype != "multipart/form-data":
        abort(415, "Send a multipart/form-data cover upload.")
    if request.form or set(request.files) != {"cover"} or len(request.files.getlist("cover")) != 1:
        abort(400, "Upload one file named cover.")
    try:
        from ai.computer_vision.cover import MAX_BYTES
        image = request.files["cover"].stream.read(MAX_BYTES + 1)
        if len(image) > MAX_BYTES:
            abort(413, "The cover exceeds 8 MiB.")
        scan, warnings = recognition_service.recognize(image, g.reader_id)
    except ValueError as exc:
        abort(400, str(exc))
    except (ImportError, RuntimeError):
        abort(503, "Recognition is currently unavailable.")
    return {"scan": result(scan), "warnings": warnings}, 201, {
        "Location": url_for("api.scan", scan_id=scan.id)}


@api.get("/recognitions/<int:scan_id>")
def scan(scan_id):
    try:
        return {"scan": result(recognition_service.get_scan(scan_id, g.reader_id))}
    except LookupError:
        abort(404, "Scan not found.")


@api.put("/recognitions/<int:scan_id>/confirmation")
def confirm(scan_id):
    book_id = integer(body("book_id")["book_id"])
    try:
        return {"scan": result(recognition_service.confirm(scan_id, book_id, g.reader_id))}
    except LookupError:
        abort(404, "Scan or edition not found.")
    except ValueError as exc:
        abort(400, str(exc))
