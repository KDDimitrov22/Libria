# Reading journal, goals and friends

Sign in and open **Reading journal** from the dashboard or profile. On an edition choose **Log pages, review or share**. Enter the edition length and either your current page or a percentage. The journal stores the current position. Only movement beyond the highest page previously logged for that edition counts as a new session. Paused and abandoned shelves can be resumed. Marking a book completed is a separate action.

On Flutter the dashboard, profile and book details lead to the same journal. Both clients read and write through the backend. A successful save updates the shared database; the other client sees it on its next fetch. The feature requires a connection.

## Points and levels

| Activity | Default XP | Award rule |
|---|---:|---|
| Complete an edition | 100 | First completion for that reader and catalogue edition, including after removing it from the shelf. |
| Read 50 pages | 10 | Every cumulative block of 50 new pages across editions. Partial blocks carry over. |
| Write a review | 20 | One private review award per completed edition. Editing the text retains the original award. Ratings are independent. |
| Weekly goal | 50 | First qualifying weekly goal each UTC calendar week. More goals can be completed in the same week. |
| Monthly challenge | 150 | First qualifying challenge each calendar month. Ordinary monthly and annual goals track progress without a bonus. |
| Seven-day streak | 50 | On the seventh consecutive active date of a run. A missed day leaves earned XP intact. |

Activity times and periods use UTC. Weeks begin on Monday. Reading consistency counts distinct days with new pages or a first completion. The history includes zero-XP sessions so a reader can inspect partial progress. The server sums the journal for lifetime XP and subtracts successive level costs, starting at level 1. Each cost is `round(100 × level^1.25)`. Level 2 begins at 100 lifetime XP and level 3 at 338.

Operators can override the default values before startup with `LIBRIA_XP_COMPLETION`, `LIBRIA_XP_PAGES`, `LIBRIA_XP_REVIEW`, `LIBRIA_XP_WEEK`, `LIBRIA_XP_CHALLENGE` and `LIBRIA_XP_STREAK`. Each accepts an integer from 0 to 10,000. Changes apply to future transactions. Current safeguards limit a new-page session to 300 pages, a day to 500 new pages and a day to five new completions. A reader can correct the displayed position without earning pages twice. Edition length is fixed after the first page log. Reading is self-reported; these bounds cannot verify that a physical book was read.

## Goals, badges and recommendations

Set a weekly page or reading-day target, monthly or annual book target, or a genre goal. Genre exploration counts distinct genres on completed books in the period that the reader had not completed before that period. Monthly challenges also support recommended books and a particular genre. Suggested genres prioritize explicit choices and then prior completions. Targets can be adjusted while active. Period counts include qualifying activity already recorded in the same period.

Accepted friends who share activity can display their monthly challenges. Joining creates a personal target linked to that challenge. Each participant keeps independent progress and rewards. The achievement gallery shows all ten badges, their thresholds, progress and saved unlock dates.

Libria records the first delivery of a recommended edition to a reader. A completion counts toward Recommendation Explorer when that delivery preceded completion. Historical completions stay excluded from future picks after shelf changes. XP, streaks, social position and reading speed are absent from recommendation scoring. Completing a scan still requires separate reader actions to change shelf status or preferences.

## Privacy and rankings

All accounts start with public profiles, global ranking, comparisons and activity sharing switched off. Exact username lookup allows sending a request to a known reader. Prefix discovery requires public-profile opt-in. Friends use initials as avatars. A reader chooses each edition to share; reviews remain private. Recent activity and shared challenges require accepted friendship and activity-sharing consent. Comparative statistics require both readers to enable comparisons.

A reader can accept, decline, cancel, remove, block, unblock or report. Blocking removes friendship and suppresses discovery, profiles and rankings in either direction. Unblocking leaves the readers unconnected. Reports are visible to administrators at `/admin/reports`. Reporting updates one private report per reporter/subject pair. There is no direct message channel.

Rank by XP, completions, pages or active reading days. Friend rankings include eligible friends and the viewer. Global rankings include readers who opted into both comparisons and global rankings. Week and month filters apply to journal timestamps. SQL ranks the full eligible population before pagination (20 rows per page); equal scores use ascending account ID. An eligible viewer's position appears even outside the displayed page.

## API and implementation

- `GET /api/v1/journal` returns the viewer's level, navigation and journal panels. Select `view=overview|book|badges|goals|friends|friend|rankings|privacy`. Use `book` or `reader` for the relevant ID, `name` for search, and `scope`, `period`, `metric`, `page` for rankings. History also supports pagination.
- `POST /api/v1/journal/actions` accepts a bearer-authenticated command. For example, `{"action":"pages","book":1,"total":240,"unit":"page","position":50}`. The user ID comes from the authenticated identity. Form descriptors in the journal specify available commands, fields and choices; each endpoint enforces authorization and validates values independently.
- Web forms use session authentication and CSRF. Native Flutter controls render the same permitted forms and data. A successful journal command returns the current server-calculated level. Existing shelf status calls retain their HTTP 204 response, with an optional level-up header.
- Reading mutations acquire the reader's PostgreSQL row lock. Book events, goal completion, badges and XP commit in one transaction. Per-reader unique event keys protect retryable rewards. Friendship transitions lock both accounts in ID order.
- Run `.\.venv\Scripts\python -m flask --app app db upgrade` before using this release on another installation. Revision `c36f4910be15` adds journal and social tables and two status values. At rollout it imports existing completed shelf records once at 100 XP each, retaining their dates and initializing eligible completion, genre and streak badges. It cannot reconstruct earlier deleted shelf records, pages never logged or previously unrecorded recommendation deliveries. Downgrading discards progression and social data and maps paused/abandoned shelves to Want to Read.

## Verifying the journal

Run `.\.venv\Scripts\python -m pytest -q tests/functional/test_progression.py` from the repository root for the shelf, rewards, achievements, privacy and ranking workflows. To exercise PostgreSQL locking and migration backfill, set `LIBRIA_TEST_POSTGRES` to a disposable PostgreSQL test database whose user can create schemas, then run `.\.venv\Scripts\python -m pytest -q tests/integration/test_progression_postgres.py`. That test runs three simultaneous updates and checks the resulting session count, pages, completions and XP. In the mobile directory, run `flutter test` for the native journal controls.

[API contract](openapi.json) · [Windows setup](local_deployment.md)
