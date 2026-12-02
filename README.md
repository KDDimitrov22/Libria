# Libria

Libria is an intelligent book-discovery platform. It currently includes the
Phase 1 application/persistence foundation and the first two Phase 2 slices:
reader registration/profile management plus searchable catalogue browsing.

## Architecture

The application uses an MVC structure extended with a service and repository
layer:

- `controllers/` translates HTTP requests into application actions.
- `services/` will own business workflows and transactions.
- `repositories/` will own database queries, keeping SQLAlchemy out of routes.
- `models/` owns the relational schema and ORM relationships.
- `ai/` is deliberately isolated from web code for future training and
  inference modules.

`app.py` is only an application factory and entry point. Extension instances
live in `extensions.py` to avoid import cycles. Configuration is a package
rather than a top-level `config.py`: this allows the requested database module
to be imported unambiguously as `config.database`.

### Phase 1 schema

`User` is the central account entity. It connects to explicit interactions
(`Rating`, `Favorite`, `ReadingHistory`), explicit/derived genre preferences,
recognition attempts and recommendation deliveries. `Book` relates many-to-many
to both `Author` and `Genre`. `MLModel` records a versioned artifact; it is
linked to recommendation history without requiring a model to exist yet.

The schema includes database constraints for duplicate user/book interactions,
rating bounds, preference bounds, and recommendation ranking. Indexes cover
common lookup and filtering fields. Model tables are intentionally created by
migrations, not during normal application startup.

```mermaid
erDiagram
    USER ||--o{ RATING : gives
    USER ||--o{ FAVORITE : saves
    USER ||--o{ READING_HISTORY : tracks
    USER ||--o{ USER_GENRE_PREFERENCE : chooses
    USER ||--o{ RECOMMENDATION_HISTORY : receives
    USER ||--o{ BOOK_RECOGNITION_HISTORY : submits
    BOOK ||--o{ RATING : receives
    BOOK ||--o{ FAVORITE : is_saved
    BOOK ||--o{ READING_HISTORY : is_tracked
    BOOK }o--o{ AUTHOR : written_by
    BOOK }o--o{ GENRE : classified_as
    GENRE ||--o{ USER_GENRE_PREFERENCE : preferred_as
    ML_MODEL ||--o{ RECOMMENDATION_HISTORY : generates
    BOOK o|--o{ BOOK_RECOGNITION_HISTORY : matched_as
```

## Prerequisites

- Python 3.11 or newer
- PostgreSQL 15 or newer

## Local setup

Create a PostgreSQL role/database, for example:

```sql
CREATE USER libria WITH PASSWORD 'choose-a-local-password';
CREATE DATABASE libria OWNER libria;
```

Create and activate a virtual environment, then install dependencies:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `SECRET_KEY` and `DATABASE_URL` in `.env`, then apply the committed initial
migration:

```powershell
$env:FLASK_APP = "app:create_app"
flask db upgrade
flask --app app run --debug
```

Open `http://127.0.0.1:5000/`; `GET /health` confirms the web foundation.

## Tests

```powershell
py -m pytest --cov=models --cov=controllers
```

Tests use an isolated in-memory SQLite database and verify the application
factory, routes, ORM relationships, uniqueness constraints and password hashing.
PostgreSQL is still the supported development and production database.

When a later model change is ready, generate a new revision with
`flask db migrate -m "Describe the change"`, inspect it, and apply it with
`flask db upgrade`. Do not run `flask db init` again: the Alembic environment
and initial migration are already versioned in `migrations/`.

## Roadmap

1. **Foundation (complete):** Flask factory, configuration, migrations,
   initial relational schema and tests.
2. **Core application (in progress):** authentication, protected profiles and
   catalogue search/filtering/sorting are complete; ratings and favourites
   follow through controller/service/repository flows.
3. **Data and ML (Phase 3):** the local Book-Crossing import, cleaning,
   exploratory analysis, split/export pipeline, popularity, TF-IDF content,
   TruncatedSVD collaborative, and configurable hybrid recommendation models
   are implemented. See [`docs/data_pipeline.md`](docs/data_pipeline.md) and
   [`docs/recommendation_engine.md`](docs/recommendation_engine.md). A licensed
   source dataset must be supplied locally before the evaluation command can
   produce real metrics.
4. **Computer vision:** upload validation, image preprocessing, OCR, CLIP-based
   matching and a user-confirmation flow.
5. **Integration:** recommendation history, interest-profile updates and
   recognition-to-interaction workflows.
6. **Quality and delivery:** end-to-end tests, performance evaluation,
   diagrams and final documentation.

## Foreseeable technical considerations

- PostgreSQL is required because production migrations and query behaviour need
  to be validated on the target database; SQLite is test-only.
- Recommendation metrics require chronological train/validation/test splits to
  prevent interaction leakage.
- CLIP and PaddleOCR add substantial model downloads and platform-specific
  dependencies. They will be optional, lazy-loaded Phase 4 dependencies rather
  than part of the basic web server install.
- OCR and visual matching can be ambiguous. Phase 4 will retain candidates and
  confidence scores, then require user confirmation before recording a positive
  interest signal.
