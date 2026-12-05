# Install, operate and use Libria

## Set up the backend

Use 64-bit Windows, Python 3.11 or later with compatible Paddle wheels, and PostgreSQL 15 or later. The recorded CPU evaluation used Python 3.13.2. Allow space for the OCR model cache and the processed CSVs if reproducing evaluation. The browser only needs the running Flask application. Flutter development requires a separate Flutter SDK. Native iOS compilation requires macOS and Xcode.

1. From the repository root in PowerShell, create the environment and local configuration. Preserve an existing environment and its keys.

   ```powershell
   if (!(Test-Path .venv\Scripts\python.exe)) { py -3.11 -m venv .venv }
   $python = (Resolve-Path .venv\Scripts\python.exe).Path
   & $python -m pip install -r requirements.txt -r requirements-recognition.txt
   & $python -m pip check
   if (!(Test-Path .env)) { Copy-Item .env.example .env }
   ```

2. For a fresh database, connect as a PostgreSQL administrator using SQL Shell (psql). Create a login and set its password at the interactive prompt. Skip creation when using an existing Libria database.

   ```sql
   CREATE ROLE libria LOGIN;
   \password libria
   CREATE DATABASE libria OWNER libria;
   ```

3. Configure the ignored `.env` and restrict PostgreSQL to loopback. Use a URL-encoded password if it contains URI delimiters. For a fresh installation generate a signing key locally with `python -c "import secrets; print(secrets.token_hex(32))"`. The [deployment guide](local_deployment.md) includes the Windows service restart and listener check.

   | Setting | Purpose |
   |---|---|
   | `SECRET_KEY` | Persistent private Flask signing key. Hosted mode requires a unique strong value of at least 32 characters. |
   | `DATABASE_URL` | SQLAlchemy URL shaped like `postgresql+psycopg://USER:PASSWORD@127.0.0.1:5432/DBNAME`. |
   | `FLASK_ENV` | Selects development, testing or production when calling the factory directly. Hosting scripts explicitly choose production. |
   | `LOG_LEVEL`, `MAX_CONTENT_LENGTH` | Configured logger level and HTTP body size in bytes. Default body limit is 10 MiB. The recognition service separately limits image bytes to 8 MiB. |
   | `PADDLE_PDX_CACHE_HOME` | Optional PaddleX model cache. Hosted runs pick up the existing project-local cache when available. |
   | `LIBRIA_PUBLIC_URL` | Assigned HTTPS origin for explicitly confirmed public hosting. ngrok credentials belong in the Windows user's private agent configuration. |
   | `LIBRIA_API_URL` | Flutter build-time HTTPS URL ending in `/api/v1`. Set via Dart define or Codemagic environment group. |

4. Confirm the target database. Back up an existing database before schema changes. From PowerShell, inspect and apply the committed migrations. On an existing installation, `current` and `heads` should agree after upgrade.

   ```powershell
   & $python -m flask --app app db current
   & $python -m flask --app app db heads
   & $python -m flask --app app db upgrade
   & $python -m flask --app app db current
   ```

5. To reproduce the dataset-backed demo, obtain the Book-Crossing books, users and ratings CSVs and place them in `ai/datasets/raw/`. Preprocess them, then import the twelve selected demo editions. The first command prepares offline data; the second writes the demo catalogue to PostgreSQL. Repeated demo imports skip ISBNs already present. Existing populated installations can start directly. [Dataset source, terms and file layout](data_pipeline.md)

   ```powershell
   & $python -m ai.datasets.pipeline --seed 42 --reference-year 2026
   & $python -m flask --app app main demo-catalogue
   ```

6. Warm the English OCR models using the same cache as the host. First use may download model files.

   ```powershell
   $env:PADDLE_PDX_CACHE_HOME = Join-Path (Get-Location) 'instance\paddlex'
   & $python -c "from ai.computer_vision.readers import _engine; _engine()"
   .\scripts\start_libria.bat
   ```

Open `http://127.0.0.1:5000/` and check `/health`. Waitress serves the web pages, static assets and API in one process. For local development the equivalent Flask development entry point is `& $python -m flask --app app run --host 127.0.0.1`. Use one server at a time. Stop the hosted instance with `.\scripts\stop_libria.bat`. For public HTTPS, follow the explicit ngrok setup and confirmation procedure. [Windows hosting and troubleshooting](local_deployment.md)

## Reader and administrator guide

| Task | Actions and observable result |
|---|---|
| Discover a book | Open Catalogue, search by title or author, filter by genre and open an edition. The detail page shows its available metadata and aggregate rating. |
| Build a shelf | Register or sign in. On an edition, save a favourite, select a reading status or submit a score from 1 to 5. Open Library to check the saved state. Updating a rating changes the reader's existing score. |
| Personalize discovery | In Profile select genres, authors and a recommendation mode. Open Recommendations and switch between Top 5 and Top 10. Read the explanation. Rated and completed editions are excluded, so a small catalogue can return fewer books. |
| Identify a cover | Open Identify a book, select a JPEG/PNG or use the camera field, then submit. Check title, author and ISBN before confirming. If all matches are wrong, leave them unconfirmed and try another image. Use the book detail page for subsequent shelf actions. |
| Manage the catalogue | An operator can grant an existing account the admin role with `flask --app app admin grant USERNAME` in the project environment. At `/admin/` that account can inspect counts and maintain books, authors and genres. Use a dedicated demo account for reader workflows. |

## Run the mobile client

On Windows, install Flutter 3.38.9, open `mobile/` and run `flutter pub get --enforce-lockfile`, `flutter analyze` and `flutter test`. Use the opt-in Dart-to-Flask test for a local API exercise. On a Mac with a connected iPhone or booted simulator, run the following in `mobile/`, substituting the reachable HTTPS origin:

```sh
flutter pub get --enforce-lockfile
flutter devices
flutter run -d DEVICE_ID --dart-define=LIBRIA_API_URL=https://YOUR_HOST/api/v1
```

For a cloud build, connect the repository to Codemagic and set `LIBRIA_API_URL` in the `libria_backend` group. The root YAML defines **Libria iOS simulator** and **Libria signed iOS archive**. The first builds, installs and launches on a cloud simulator. The second requires a matching Apple bundle ID, distribution certificate and provisioning profile and produces an IPA for distribution. Keep signing materials in the service's credential store. Build configuration is present; a signed device run remains to be verified. [Mobile setup, signing and device checks](../mobile/README.md)

## Operating the demo

Keep the hosting console visible to the operator. Startup prints catalogue and health check outcomes. Flask handles browser validation errors in forms; the API returns JSON errors with HTTP status codes. Unexpected API exceptions roll back the database session and log a traceback server-side. Recognition can return a warning if one reader fails and another signal remains. Check the console for database and model initialization failures. Access to logs should be restricted since diagnostic output can contain local paths and request details. Dedicated log rotation, monitoring and backup automation remain operational work.

CSS, JavaScript and bundled assets live in `static/`. Some catalogue cover URLs refer to externally hosted images. Browser rendering can therefore depend on network availability. Uploaded recognition images are decoded in memory and discarded; scan metadata and confirmation are persisted. Preserve PostgreSQL, the private environment configuration and the OCR cache when moving a demonstration installation.
