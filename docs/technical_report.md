# Libria technical report

Libria helps a reader answer two questions: which book should I try next, and is the book in my hand in this catalogue? The first answer is a ranked list with explanations. The second is a list of possible editions that the reader can confirm. That distinction matters when two editions share a title and author, or when a reader scans a gift for someone else.

## System boundaries

The browser renders Jinja templates with HTML, CSS and JavaScript. The iOS client uses Flutter and calls the same Flask backend over HTTPS. Both clients use a single PostgreSQL catalogue and reader account. The application serves a modest live catalogue. The larger Book-Crossing snapshot supplies offline evaluation data. [Installation and requirements](installation_and_use.md)

```mermaid
flowchart LR
    Browser --> Web[Flask web blueprints and forms]
    Phone[Flutter client] --> API[Flask /api/v1 blueprints]
    Web --> S[Application services]
    API --> S
    S --> Repo[Repositories and SQLAlchemy]
    Repo --> DB[(PostgreSQL)]
    S --> Rank[TF-IDF, SVD and popularity]
    S --> Scan[Image preparation, OCR and matching]
    CSV[Book-Crossing CSVs] --> Split[Clean data and split interactions]
    Split --> Eval[Offline model comparison]
    Split --> Demo[Demo catalogue import]
    Demo --> DB
```

### A request through the system

For a recommendation, a controller checks identity and the requested list size. The discovery service reads the reader's settings. The recommendation repository selects catalogue metadata, ratings, preferences and excluded books. The service fits the components, ranks eligible editions and resolves their IDs to display records. A browser receives HTML and a phone receives JSON. Both get the same explanation. [Algorithm details](recommendation_engine.md)

| Location | Responsibility |
|---|---|
| `app.py`, `config/`, `extensions.py` | Select configuration, initialize database, sessions and CSRF, register blueprints. |
| `controllers/`, `controllers/api/`, `forms/` | Parse HTTP requests, validate forms or JSON, authorize access and select a response. |
| `services/` | Coordinate account changes, catalogue administration, shelves, recommendations, scan confirmation and device tokens. |
| `repositories/`, `models/`, `migrations/` | Query and persist relational data, declare constraints and evolve the schema. |
| `ai/` | Clean external data, generate exploratory plots, fit ranking models, run OCR and evaluate results. |
| `templates/`, `static/`, `mobile/lib/` | Browser templates and assets, Flutter screens, shared widgets and API client. |
| `scripts/`, `tests/`, `mobile/test/` | Windows host lifecycle and verification of Python, browser and mobile workflows. |

## Database design

A book row represents a catalogue edition. ISBN, where available, helps distinguish editions. Authors and genres can each describe many books. User/book pairs carry separate meanings: saving a favourite, giving a rating and completing a book can all happen independently. [Core ER diagram](../README.md#phase-1-schema)

| Tables | Relationships and integrity |
|---|---|
| `books`, `authors`, `genres`, `book_authors`, `book_genres` | Two association tables represent authorship and genre membership. A genre can have a parent. Book aggregates support popularity ranking. |
| `users`, `api_tokens` | One account can own several expiring device credentials. The database holds their digests and the account's password hash. |
| `ratings`, `favorites`, `reading_history` | Each table enforces one record per reader and edition. Scores range from 1 to 5. Updating a reading record changes its status and associated dates. |
| `reader_settings`, `user_genre_preferences`, `preferred_authors`, `recent_views` | Store the weighting preset, genre and author choices and the latest view of an edition by a reader. |
| `book_recognition_history` | Records scan ownership, OCR text, candidate metadata and the edition selected on confirmation. |
| `recommendation_history`, `ml_models` | The delivery service records the first time each reader receives an edition, including rank and explanation. A feedback UI and model registry workflow remain future work. |
| `book_progress`, `reading_events`, `earned_badges`, `reading_goals` | Per-edition page position and sharing, immutable reward keys, saved badge unlocks and personal or linked challenge targets. |
| `social_settings`, `friendships`, `reader_blocks`, `reader_reports` | Explicit consent, directional requests in unique account pairs, independent blocks and administrator-visible reports. |

Migrations advance from the initial schema through reader settings, per-device tokens and the reading journal. Alembic revision `c36f4910be15` is the current head. Foreign keys and database uniqueness constraints provide a second line of validation for concurrent writes. [Reading journal](reading_journal.md)

## Recognition

The upload service validates size, type and dimensions, applies EXIF orientation, reduces the long edge to 1,800 pixels and enhances grayscale contrast. PaddleOCR reads English text on CPU. The colour image supplies a separate barcode signal. The matcher also checks ISBN-like text against ISBN checksums. It compares recognized lines with catalogue fields, including adjacent lines for split titles.

An exact ISBN receives score 1. Otherwise, a candidate needs title similarity of at least 0.65 or author similarity of at least 0.85. Its score is `0.72 × title + 0.24 × author + 0.04 × publisher`. Up to five candidates survive ranking. The user selects an edition before taking a shelf action. These scores measure metadata agreement. Independent field accuracy, confidence calibration and full-catalogue latency remain open. [Recognition implementation and limits](book_recognition.md) · [Measured outcomes](phase8_evaluation.md)

## Mobile and API

`mobile/lib/main.dart` initializes the app and restores authentication. Screens in `ui/` implement account, discovery, reader and scan workflows. The Dio client in `data/api.dart` owns the configurable API base, bearer headers, secure token storage and error handling. A private 401 ends the session. Camera and gallery selection use the native picker. The reader previews the image before sending a multipart upload and confirms a candidate in a second request.

The API is versioned at `/api/v1`. Catalogue reads are public and paginated. Authentication issues a separate revocable token per login. Private routes scope operations to that reader. JSON carries normal requests and responses. Recognition uses multipart input and returns a synchronous JSON result. The OpenAPI document describes allowed fields, methods, status codes and error bodies. [API guide and examples](mobile_api.md) · [OpenAPI JSON](openapi.json) · [iOS build guide](../mobile/README.md)

## Security and operations

Browser writes use Flask-WTF CSRF tokens. Secure public-mode cookies carry browser sessions. Passwords are hashed, roles guard administrative operations and scan confirmation checks ownership and candidate membership. Uploaded bytes are discarded after processing. An operator grants administrative access locally. The Windows host uses Waitress on loopback, checks PostgreSQL before serving and requires explicit confirmation to publish through ngrok. The HTTPS origin and secrets come from deployment configuration. Public registration and synchronous CPU inference make request throttling a priority for a larger deployment. [Hosting controls](local_deployment.md) · [Final review](final_review.md)
