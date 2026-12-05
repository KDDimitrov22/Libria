# Identifying a book cover

## Windows CPU verification

Use a 64-bit Windows Python environment. From the project root in a network-enabled
PowerShell session, run the following using the same interpreter for every step.
The recognition requirements select PaddleOCR 3.3.2, whose general OCR pipeline
exposes the text and per-line scores used here. Local compatibility requires a
successful model load and inference.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt -r requirements-recognition.txt
& $python -m pip check
& $python -c "import paddle, paddleocr; print(paddle.__version__, paddleocr.__version__); paddle.set_device('cpu'); paddle.utils.run_check()"
& $python -c "from ai.computer_vision.readers import _engine; _engine()"
$env:LIBRIA_HOBBIT_COVER = (Resolve-Path '.\hobbit-front.jpg').Path
& $python -m pytest -q -s tests/integration/test_live_cover.py
```

Allow the initial model download to finish. On an offline machine, prepare
a wheelhouse on matching Windows/Python with `pip download -r requirements.txt
-r requirements-recognition.txt -d wheelhouse`, install with
`--no-index --find-links wheelhouse`, and transfer the model cache populated
by the warm-up step. The test expects the front of the Ballantine edition of
The Hobbit (ISBN 0345272579). It uses an isolated catalogue with another
Hobbit edition so reader confirmation resolves the edition. Capture pytest
output to retain the observed text, diagnostic scores, candidates and selection.

Install the base requirements and then run `python -m pip install -r requirements-recognition.txt` in a PaddlePaddle-supported CPU Python environment. Apply the existing database migration and populate the Libria database with books and authors. Offline Book-Crossing CSV exports are separate from the live catalogue. Sign in and open **Identify a book**. Mobile browsers can open the rear camera from the camera field.

Warm the English OCR models with `python -c "from ai.computer_vision.readers import _engine; _engine()"` before a demonstration. First use requires model downloads or a populated Paddle model cache. The application uses PaddleOCR 3.x text lines and recognition scores. See the [PaddleOCR pipeline documentation](https://www.paddleocr.ai/v3.3.0/en/version3.x/pipeline_usage/OCR.html).

JPEG and PNG headers, dimensions and byte size are checked before full decoding. EXIF orientation is applied and the long edge is capped at 1800 pixels. OpenCV locally enhances grayscale contrast. Barcode decoding uses the color image via ZXing or OpenCV's barcode detector. ISBN checksums and the 978/979 prefix distinguish book identifiers from other retail barcodes.

Matching searches the local catalogue. No remote metadata credentials or API requests are required. The search compares OCR lines and adjacent lines with edition titles, authors and publishers. Exact validated ISBN matches rank first. Otherwise the ranking weights title, author and publisher text similarity at 72%, 24% and 4%. The score describes agreement with catalogue fields and has no probability calibration. Up to five candidates are shown, including editions with the same title. Glare, unusual layouts, cropped text, unsupported scripts and missing catalogue editions can prevent identification. Fuzzy search scans catalogue metadata in batches and is intended for a modest demonstration catalogue.

Images are discarded after processing. History retains an opaque generated reference, OCR text, candidate metadata and the user's confirmation. Confirmation links the scan to an edition without modifying reading preferences. CLIP matching is deferred pending trials on labelled photographs.

Run `python -m pytest tests/functional/test_recognition.py` with vision dependencies installed. The generated cover fixture exercises decoding and the confirmation workflow with controlled OCR text. Real-cover accuracy requires labelled photographs and installed OCR models.

## Photographing a cover in the web app

Sign in and open **Identify a book**. Choose **Open camera**, allow camera access, frame the cover and select **Take photo**. Review the image before selecting **Find book**. Opening the camera again lets you retake it. Live camera access requires HTTPS or a local loopback address and a compatible browser. The upload field also accepts an existing JPEG or PNG.

**My previous scans** shows your own recognition attempts, newest first. Select a confirmed title to open its catalogue entry, or reopen a possible match to confirm the edition. An unmatched attempt is listed as an unidentified cover. The list stores recognition results and dates. Original photographs are discarded after processing.

To try recognition without a photograph, select **Use sample** beside an example book and then **Find book**. The browser creates a sample image from the catalogue title and author. The recognition service processes it through the same OCR workflow as an upload.
