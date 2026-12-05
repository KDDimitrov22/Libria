# Libria platform evaluation

Windows, 4 December 2026. All recognition experiments used English PaddleOCR on CPU. The Flask and Flutter integration fixtures used disposable SQLite databases. A separate read-only Flask migration check connected to the configured PostgreSQL database and reported revision `851df492cc71 (head)`.

## Test execution

The final pytest run passed all 55 tests in 61.64 seconds, including the live CPU upload and the new CSRF registration regression test. Paddle emitted one warning about the optional ccache tool. Pytest covered 1,910 of 2,363 executable statements (80.83%) across AI, controllers, models, repositories and services. Offline evaluation processes and the browser ran outside the coverage collector. [Coverage by file](phase8-coverage.md) · [Coverage XML](phase8-coverage.xml)

All 10 Flutter tests passed on Windows, including the Dart-to-Flask integration test. Native device checks remain open.

One headless Microsoft Edge end-to-end test passed against the CSRF-enabled Flask fixture. It registered a reader, signed out and back in, searched for a title, saved a favourite, marked the book as read, displayed a recommendation, checked the empty-upload message, uploaded the real Hobbit cover and confirmed the selected edition. The browser reported no uncaught page errors during the passing run.

## Recommendation quality

Book-Crossing supplied 271,064 catalogue books and 821,092 training, 105,049 validation and 105,049 test interactions. The split audit found no repeated user/book pairs within or across splits. The source has no timestamps, so the experiment used a seeded per-user random holdout. Each method ranked the same catalogue, excluding the reader's training interactions. Training used only the training split. The validation grid selected weights by NDCG@10, yielding 0.4 content, 0.4 collaborative and 0.2 popularity. Evaluation used seed 42 and 500 of the 11,517 test readers with a positive holdout.

| Method | Precision@10 | Recall@10 | NDCG@10 | MAP@10 | Catalogue coverage | Diversity |
|---|---:|---:|---:|---:|---:|---:|
| Popularity | 0.00020 | 0.00200 | 0.00100 | 0.00067 | 0.0063% | 0.66273 |
| Content | 0.00740 | 0.04225 | 0.02703 | 0.01850 | 1.3270% | 0.52954 |
| Collaborative SVD | 0.00260 | 0.01850 | 0.01128 | 0.00823 | 0.1649% | 0.86461 |
| Hybrid | 0.00840 | 0.05365 | 0.03053 | 0.01994 | 1.1407% | 0.60375 |

The hybrid recovered the most relevant books, with 42 observed hits across 5,000 recommendation slots. Content reached the most distinct books but produced the most similar lists internally. SVD gave the highest within-list diversity and lower retrieval quality than content. Popularity works without a reader profile, but its lists reached just 17 distinct books across the cohort.

Precision, recall, discounted gain and average precision are macro-averaged over readers. Coverage divides distinct recommended books by catalogue size. Diversity averages one minus metadata cosine similarity over within-list pairs. Sparse observations leave many recommendations unrated. The results describe retrieval of known positives for this cohort and cannot establish reader satisfaction or a statistically significant ranking difference. Book-Crossing lacks genres and descriptions. Raw metrics, input hashes, package versions and the validation result are in [the experiment output](phase8_recommendations.json).

## Cover recognition

The original Hobbit photo yielded “THE”, “HOBBIT”, “J.R.R. TOLKIEN” and “THE WORLDWIDE BESTSELLER”. The title word and author had OCR line scores of 0.9995 and 0.9969. Two fixture editions had the same title and author. Both tied in every condition, and the Flask integration test explicitly confirmed ISBN 0345272579. The matcher found no candidates when both Hobbit editions were removed.

| Input from the same photo | Score for each Hobbit edition |
|---|---:|
| Original | 0.960 |
| Gaussian blur | 0.888 |
| Half brightness | 0.960 |
| Perspective distortion | 0.888 |
| Upper half only | 0.780 |

The four transformations measure sensitivity to changes in one photograph. They provide no independent observations of other cameras, print editions, or real low-light conditions. Match scores rank candidates and have no probability calibration. See [the OCR lines, barcode outputs and ranked candidates](phase8_cover_results.json).

### Additional titles

The separate digital-cover experiment used four Standard Ebooks front covers and a three-title catalogue. No image yielded a barcode. The matcher returned the expected title alone for each in-catalogue book and no candidates for the excluded book.

| Digital cover | Accepted OCR text, joined across lines | Catalogue outcome |
|---|---|---|
| Pride and Prejudice | PRIDE AND PREJUDICE JANE | Pride and Prejudice, 0.713 |
| Frankenstein | FRANKENSTEIN MARY SHELLEY | Frankenstein, 0.960 |
| Dracula | DRACULA BRAM STOKER | Dracula, 0.960 |
| Jane Eyre | CHARLOTTE BRONTE JANE EYRE | No match, as expected |

OCR missed Austen's surname even on a digital cover. These clean cover designs and small fixture catalogues limit generalization to real shelves and a full catalogue. [Source images, hashes and per-line scores](phase8_digital_covers.json)

In the browser's two-book fixture, both *The Hobbit* and *The Two Towers* appeared for the Hobbit photograph. The shared author can therefore surface an incorrect title as an alternative. The browser test selects the candidate by ISBN before confirming. The concurrent OCR stress observed during development also caused one browser request to exceed its 180-second test deadline. This evaluation did not measure production throughput.

## Security and reliability

Read-only inspection of the PostgreSQL schema confirmed unique user/book pairs and foreign keys to both users and books for ratings and favourites. PostgreSQL also enforces rating scores from 1 through 5. The automated write workflows used SQLite, so PostgreSQL concurrency and deployment load remain unmeasured.

The backend tests exercised password hashing, registration and login validation, CSRF, administrator permissions, token expiry and revocation, disabled accounts, private recognition records, invalid API inputs, malformed and oversized images, minimum image dimensions, and duplicate library actions. Git ignores the local environment file. Testing found a SQLite fixture cleanup issue. The fixture now disposes the connection pool after dropping its temporary schema.

Flutter tests covered onboarding, session restoration and expiry, navigation at phone and tablet sizes, Top-10 explanations, library synchronization, camera denial, cancelled selection, upload and confirmation. The Dart API integration test used a live Flask fixture. The platform permission prompt, physical camera, iOS Keychain and deployment TLS still require device verification.

## Reproduction

Run from the repository root with the documented backend and CPU recognition dependencies installed. Set the cache path only if using the project-local model cache.

```powershell
$env:LIBRIA_HOBBIT_COVER = (Resolve-Path the-hobbit.jpg).Path
$env:PADDLE_PDX_CACHE_HOME = (Resolve-Path instance/paddlex).Path
$python = (Resolve-Path .venv/Scripts/python.exe).Path
& $python -m pytest -q --cov=ai --cov=services --cov=models --cov=repositories --cov=controllers --cov-report=markdown:docs/phase8-coverage.md --cov-report=xml:docs/phase8-coverage.xml
& $python -m ai.evaluation.recommendation_experiment --seed 42 --k 10 --maximum-users 500 --output docs/phase8_recommendations.json
& $python -m ai.evaluation.cover_experiment the-hobbit.jpg --output docs/phase8_cover_results.json
& $python -m ai.evaluation.digital_cover_experiment instance/phase8-covers --output docs/phase8_digital_covers.json
& $python -c "from PIL import Image; Image.open('the-hobbit.jpg').save('instance/mobile-hobbit.png')"
$mobileCover = (Resolve-Path instance/mobile-hobbit.png).Path
Push-Location mobile
flutter test "--dart-define=TEST_PYTHON=$python" "--dart-define=TEST_COVER=$mobileCover"
Pop-Location
```

The recommendation command expects the [processed dataset and splits](data_pipeline.md). For the digital experiment, save the four JPEGs from the source URLs in [the digital cover results](phase8_digital_covers.json) under their title slugs, such as `pride-and-prejudice.jpg`. Check their SHA-256 values before comparing scores.

For the browser workflow, start `mobile/tool/test_server.py` with the project interpreter and model cache settings above. It prints a loopback port and seeds a temporary two-book catalogue. In a second terminal, install the browser test driver and run the test with the printed port. Use a fresh fixture server each run.

```powershell
npm.cmd install --prefix instance/phase8-browser --no-audit --no-fund playwright-core@1.65.2
$env:NODE_PATH = (Resolve-Path instance/phase8-browser/node_modules).Path
$port = Read-Host 'Fixture server port'
node tests/browser/reader.cjs $port the-hobbit.jpg
```
