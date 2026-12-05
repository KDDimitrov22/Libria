# Libria mobile API

The [reading journal API](reading_journal.md) adds reading progress, goals, friends,
privacy and period rankings. The library and current-account responses also include
the reader's server-calculated level. Reading status supports `paused` and `abandoned`.

All resource paths below are relative to `/api/v1`. The [OpenAPI 3 contract](openapi.json) describes the request bodies, response fields and allowed values for every endpoint. The running server serves the same file at `GET /api/v1/openapi.json`.

## Start the backend on Windows

From the repository root with the usual PostgreSQL connection configured, run:

```powershell
.\.venv\Scripts\python -m flask --app app db upgrade
.\.venv\Scripts\python -m flask --app app run --port 5000
```

Catalogue reads and registration are public. After registration, log in to receive a device token. Each token contains 256 bits of randomness, expires after seven days and has its own database record containing a SHA-256 digest. The API checks expiry and account activity on every authenticated request. Logout invalidates the presented token. The same account can sign in on several devices. Browser sessions and CSRF tokens continue to apply to the web interface.

## Requests and responses

The following PowerShell example uses an existing reader. `Get-Credential` prompts for their email address and password.

```powershell
$base = 'http://127.0.0.1:5000/api/v1'
$reader = Get-Credential -Message 'Enter your Libria email and password'
$body = @{email=$reader.UserName; password=$reader.GetNetworkCredential().Password} | ConvertTo-Json
$session = Invoke-RestMethod "$base/auth/login" -Method Post -ContentType application/json -Body $body
$headers = @{Authorization="Bearer $($session.access_token)"}
Invoke-RestMethod "$base/auth/me" -Headers $headers
Invoke-RestMethod "$base/recommendations?limit=5" -Headers $headers
Invoke-RestMethod "$base/auth/logout" -Method Post -Headers $headers
```

A successful login returns an object shaped like this example. The token shown is a placeholder.

```json
{"access_token":"<device token>","token_type":"Bearer","expires_in":604800}
```

| Request | Behavior |
| --- | --- |
| `POST /auth/register` | Send username, email and password. Returns 201 with the new user. |
| `POST /auth/login`, `GET /auth/me`, `POST /auth/logout` | Issue a token, read the current profile, or revoke this device's token. |
| `GET /books?q=Tolkien&scope=author&page=1&per_page=12` | Search by title or author. Filter with a genre slug and sort by popularity, rating or title. Page sizes range from 1 to 100. |
| `GET /books/{book_id}` | Retrieve an edition and its metadata. |
| `GET /recommendations?limit=5` | Returns up to five or ten eligible books, each with an explanation. The default limit is ten. |
| `GET /library`, `GET /library/history` | Retrieve the reader's shelves and ratings, or the current reading records ordered by last update. Each history record includes its status and available UTC start/completion times. |
| `PUT /library/books/{book_id}` | Send `{"status":"want_to_read"}` to add a book. Update the same resource with `reading` or `read` as progress changes. |
| `DELETE /library/books/{book_id}` | Remove the reading record. Ratings and favourites have independent lifecycles. |
| `PUT` or `DELETE /library/favorites/{book_id}` | Save or remove a favourite. Send an empty body. |
| `PUT /library/ratings/{book_id}` | Send an integer score, for example `{"score":4}`. A second submission updates the original rating. |
| `GET /preferences/choices`, `GET /preferences` | Retrieve available author/genre IDs and modes, or the current selection. |
| `PUT /preferences` | Replace all selections, for example `{"genre_ids":[],"author_ids":[],"mode":"balanced"}`. Empty arrays clear the corresponding selection. |
| `POST /recognitions` | Send one multipart file named `cover`. A successful upload returns 201, a scan, any reader warnings and its resource path in the Location header. |
| `GET /recognitions/{scan_id}` | Retrieve the saved candidates and confirmation for a scan owned by this reader. |
| `PUT /recognitions/{scan_id}/confirmation` | Send `{"book_id":123}` using an ID from the candidate list. Confirmation records the edition. The user may then choose a shelf action. |

Shelf, favourite, rating and logout operations return 204 with an empty body on success. JSON errors have a stable envelope, for example a private scan requested by another reader returns HTTP 404:

```json
{"error":{"code":404,"message":"Scan not found."}}
```

Handle 400 for invalid values or malformed JSON, 401 for invalid credentials, 404 for missing or inaccessible resources, 405 for unsupported methods, 409 for conflicting registrations, 413 for oversized uploads, 415 for an unsupported request format and 503 for unavailable recognition. A scan can succeed with zero candidates. Matching scores measure agreement with catalogue metadata. Display the candidates for confirmation. See the [recognition setup](book_recognition.md) for CPU models and image limits.

## Connecting a Flutter client

1. Use `http://127.0.0.1:5000/api/v1` for direct API checks on Windows. The shipped Flutter app requires a reachable HTTPS origin ending in `/api/v1` via the `LIBRIA_API_URL` build define. See the [mobile setup guide](../mobile/README.md).
2. Use JSON with `Content-Type: application/json` for login and mutations with JSON bodies. Save the returned token in platform secure storage and attach `Authorization: Bearer <token>` to private requests. Clear the stored token after successful logout or a 401 from a protected endpoint. Sign in again after expiry. [Flutter authenticated requests](https://docs.flutter.dev/cookbook/networking/authenticated-requests)
3. Decode JSON only for responses with a body. Use the catalogue pagination metadata to request the next page. Use the returned book IDs for ratings and shelf actions.
4. Send JPEG or PNG photographs using a multipart request with field name `cover`. Let the HTTP library set the multipart boundary. Show progress while awaiting the synchronous response and allow extra time for the first CPU inference. Treat a network timeout as an unknown outcome since retrying a submission creates a separate scan.
