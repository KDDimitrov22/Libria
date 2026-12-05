# Libria

[Reading journal and friends](docs/reading_journal.md) covers pages, XP, badges, goals,
monthly challenges, optional rankings, privacy controls and migration of existing shelves.

## Diploma submission

| For | Document |
|---|---|
| Examiners | [Technical report and system design](docs/technical_report.md) |
| Installation and first use | [Operator and reader guide](docs/installation_and_use.md) |
| Recommendation methodology | [Algorithms, equations and experiments](docs/recommendation_engine.md) |
| Client developers | [API guide](docs/mobile_api.md) and [OpenAPI contract](docs/openapi.json) |
| Demonstration | [Presentation outline and rehearsal](docs/diploma_presentation.md) |
| Submission status | [Final repository review](docs/final_review.md) and [evaluation report](docs/phase8_evaluation.md) |

For local Waitress hosting and opt-in public HTTPS on Windows, follow the
[Windows deployment guide](docs/local_deployment.md).

The [Flutter iOS application](mobile/README.md) includes setup, device testing
and Codemagic build instructions.

The [mobile API guide](docs/mobile_api.md) covers the versioned JSON endpoints,
device authentication, example requests and Flutter connection settings.
The [OpenAPI contract](docs/openapi.json) is also served at `/api/v1/openapi.json`.

Libria is a Flask application for discovering books, managing personal shelves,
and identifying physical editions from cover photographs. The web interface
uses the PostgreSQL catalogue for browsing, recommendations and scan matching.

## Architecture

The application uses an MVC structure extended with a service and repository
layer:

- `controllers/` translates HTTP requests into application actions.
- `services/` owns business workflows and transactions.
- `repositories/` owns database queries, keeping SQLAlchemy out of routes.
- `models/` owns the relational schema and ORM relationships.
- `ai/` contains preprocessing, recommendation algorithms, evaluation and CPU
  cover recognition. Services adapt their results for the web and mobile clients.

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

Set `SECRET_KEY` and `DATABASE_URL` in `.env`, then apply the committed
migrations:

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

## Using the Phase 5 interface

After applying the migrations, launch from PowerShell with the project interpreter.

```powershell
.\.venv\Scripts\python -m flask --app app run
```

Open the catalogue from the landing page. Register a reader, open a book,
choose a reading status, and save a rating or favourite. The dashboard shows
reading progress, recently viewed books and five recommendations. The
recommendations page supports five or ten picks and explains each selection.
Profile preferences control genres, favourite authors and recommendation weighting.
The balanced preset uses the Phase 3 validation weights. Other presets express
reader preferences. Models are fitted on demand for a demonstration-sized catalogue.

The local demo catalogue can be populated from the processed Book-Crossing
files with the command below. It selects twelve editions including The Hobbit,
applies editorial genre labels, and divides positive source ratings by two to
convert the ten-point scale to a five-point scale.
Repeated imports skip existing ISBNs. The importer stores aggregate counts and
means. Collaborative filtering draws on individual ratings submitted in Libria.

```powershell
.\.venv\Scripts\python -m flask --app app main demo-catalogue
```

A local operator can grant catalogue administration to an existing account
using the following command, replacing USERNAME with its registered username.

```powershell
.\.venv\Scripts\python -m flask --app app admin grant USERNAME
```

Administrators can edit books, authors and genres and inspect system counts at
`/admin/`. Readers can upload a photograph at `/recognition`, review the
candidates, and confirm the edition before choosing any shelf actions.

See the [data pipeline](docs/data_pipeline.md), [recommendation experiments](docs/recommendation_engine.md)
and [Windows CPU recognition setup](docs/book_recognition.md) for dataset,
model and optional OCR test instructions.
