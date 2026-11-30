# Dataset collection and preprocessing

## Selected source and licensing

The initial supported source is the [Book Recommendation Dataset on Kaggle](https://www.kaggle.com/datasets/arashnic/book-recommendation-dataset),
which packages the Book-Crossing data as `Books.csv`, `Users.csv`, and
`Ratings.csv`. The Kaggle dataset page describes anonymized integer user IDs,
ISBN book IDs, book metadata, and ratings where `0` is implicit feedback and
`1`-`10` are explicit ratings. Its dataset metadata declares **CC0 1.0** for
the Kaggle listing. The same page acknowledges that the underlying data was
collected from the Book-Crossing community by Cai-Nicolas Ziegler with
permission from Ron Hornbaker.

The Kaggle declaration is not a substitute for checking rights to the
underlying source and its Amazon-derived metadata. Obtain the files from the
source yourself, retain its attribution and applicable terms, and verify that
your intended use is permitted (especially commercial use). This repository
does not redistribute the dataset and does not download it automatically.

## Local layout and run

Place the three source CSV files unchanged in `ai/datasets/raw/`. The loader
accepts Book-Crossing's semicolon-delimited files and common UTF-8/Latin-1
encodings. Raw files are ignored by Git and are only read by the pipeline.

Install the project's requirements and run from the repository root:

```powershell
python -m ai.datasets.pipeline
```

Paths and split settings can be supplied explicitly:

```powershell
python -m ai.datasets.pipeline `
  --input-dir ai/datasets/raw `
  --processed-dir ai/datasets/processed `
  --export-dir ai/datasets/exports `
  --seed 42 `
  --validation-fraction 0.1 `
  --test-fraction 0.1 `
  --reference-year 2026
```

The selected seed, reference year, cleaning counts, dataset statistics, source
file sizes and SHA-256 fingerprints, and split counts are written to
`statistics.json`. Re-running with the same files, arguments, and dependency
versions reproduces the same data split. Generated
datasets, charts, and statistics are kept out of version control.

## Data decisions

- Source identifiers are read as strings (preserving leading zeroes). Cleaned
  tables retain `source_book_id` / `source_user_id` alongside normalized IDs.
- Text is Unicode NFKC-normalized and whitespace-collapsed. The original
  title, author, publisher, and location text is retained in `*_original`
  fields; case-folded keys/locations support consistent matching.
- ISBN matching removes spaces and hyphens and uppercases the identifier.
  Missing IDs are dropped; metadata rows with duplicate normalized ISBNs are
  merged in source order using the first non-empty value, and genre labels are
  unioned.
- Publication years outside `1000..reference_year + 1` become missing. User
  ages outside `5..120` become missing. Year `0` is treated as unknown, and
  fractional year/age values are invalid. Missing optional metadata is kept
  nullable rather than guessed.
- Ratings of `0` remain implicit feedback. Explicit integer ratings must be
  `1..10`; unparseable and out-of-range values are removed. Duplicate
  user/book pairs are combined by the mean explicit score when one exists,
  otherwise they remain one implicit interaction. No timestamps exist to
  determine which duplicate rating is newer.
- Interactions referencing missing users or books are removed after the
  entity tables are cleaned.
- Book-Crossing does not include genres. Genre exports and EDA report this
  honestly as unavailable; they are populated only when an input provides
  genre/category metadata.

## Outputs and recommendation inputs

- `ai/datasets/processed/`: normalized `books.csv`, `users.csv`,
  `interactions.csv`, `book_genres.csv`, and `statistics.json`.
- `ai/datasets/exports/`: disjoint `train.csv`, `validation.csv`, and
  `test.csv`; `recommendation_inputs.json`; statistics; and PNG charts for
  ratings, publication years, genres, and user activity.
- Collaborative filtering uses the split interactions; content-based methods
  use book metadata and optional genres; hybrid methods join those inputs on
  normalized `book_id`. Training and recommendation model implementation are
  outside this data-preprocessing phase.

The source has no timestamps, so chronological splitting cannot be performed.
The pipeline uses seeded per-user random holdouts for users with at least
three interactions; users with fewer interactions remain in training. Each
user/book interaction appears in exactly one split. This avoids interaction
row leakage, but it does not simulate time-based evaluation.

## Validation

The tests create temporary, tiny CSV fixtures strictly as test inputs. They do
not represent or replace a downloaded Book-Crossing dataset. Run them with:

```powershell
python -m pytest tests/unit/test_data_pipeline.py
```
