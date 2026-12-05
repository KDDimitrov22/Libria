# Phase 3 recommendation engine

Libria's Phase 3 engine is a reusable Python layer in `ai/recommendation/`.
It has no Flask routes and does not mutate database records. `RecommendationService`
adapts the current SQLAlchemy catalogue and interaction data into that layer.

## Algorithms

### Popularity baseline

For book mean rating `R`, number of ratings `v`, global weighted mean `C`, and
minimum evidence `m`, the popularity score is:

`(v / (v + m))R + (m / (v + m))C`

By default `m` is the larger of 10 ratings or the 60th percentile of observed
rating counts. This Bayesian shrinkage lowers the rank of a book supported by
only one or two high ratings.
Books with no ratings receive no popularity score; the Bayesian prior is not
treated as observed popularity evidence.
The baseline optionally gives a small deterministic boost to a new reader's
explicitly selected genres.

### Content-based filtering

`ContentRecommender` joins title, author, genres, description, themes,
keywords, and publisher into each item profile. It uses scikit-learn
`TfidfVectorizer` (English stop words and unigrams/bigrams) and cosine
similarity to the mean TF-IDF vector of the reader's positive books. Empty
metadata is represented safely; it is never guessed. Explanations name the
closest liked book and, where applicable, a shared genre.

### Collaborative filtering

`CollaborativeRecommender` forms a sparse user-item matrix and uses
scikit-learn `TruncatedSVD`. Explicit ratings are normalized to `[0, 1]`;
Book-Crossing's zero ratings are weak implicit positive interactions rather
than negative ratings. It refuses to claim personalization for unseen users
or a matrix too small to factorize, returning neutral scores so the hybrid can
fall back to content/popularity.

### Hybrid ranking

Component scores are min-max normalized over the remaining candidate set, then
combined as:

`content_weight × Content + collaborative_weight × Collaborative + popularity_weight × Popularity`

`HybridWeights` is explicit and validates non-negative coefficients. Defaults
are 0.45/0.35/0.20, but they are only starting values—not a claimed optimum.
The evaluation command selects coefficients on validation NDCG@K from a fixed
grid before performing a single test evaluation.

## Offline evaluation and leakage controls

### Mathematical interpretation

For a term or bigram $t$ in book document $d$, the vectorizer uses term count times smoothed inverse document frequency:

$$x_{dt}=\operatorname{count}(t,d)\left[1+\ln\frac{1+N}{1+\operatorname{df}(t)}\right].$$

$N$ is the number of books and $\operatorname{df}(t)$ counts books containing the term. The vectorizer L2-normalizes each document vector. A term appearing in many titles carries less distinguishing information than a rare author or phrase. Selected title and author text is repeated during document construction. For a reader with known positive books, the profile $p$ is the mean of their vectors. A candidate $x$ scores $p^Tx/(\lVert p\rVert_2\lVert x\rVert_2)$. In the live catalogue, favourites and ratings of 4 or 5 supply the positives. A preferred genre adds 0.08 to content affinity and an explicitly preferred author adds 0.25 before normalization.

Let $A$ be the sparse user-by-edition matrix. Observed explicit ratings are divided by the largest observed explicit training rating. A recorded implicit event in Book-Crossing contributes 0.25. An unobserved matrix entry is zero. Truncated SVD approximates $A$ by $U_r\Sigma_r V_r^T$, retaining at most 32 components and at most one fewer than the smaller matrix dimension. For a known user, the reconstructed row $(A_u V_r)V_r^T$ gives a ranking signal for candidate editions. Missing observations limit what can be inferred from that row.

For each component, nonconstant scores on eligible books are scaled by $(s-s_{min})/(s_{max}-s_{min})$. A zero component stays zero and a positive constant component gives all candidates equal support. The weighted sum ranks candidates; its largest weighted contribution guides the explanation. Ties use a deterministic ID ordering. With no rating history the SVD component contributes zero. Genre and author choices can still influence the ranking. With neither interactions nor preferences, catalogue popularity supplies the evidence. When all candidates lack evidence the ordering has no personalized interpretation.

### Reading the metrics

For a reader with $R$ relevant holdout books, let $h_i$ equal 1 when the item at rank $i$ is relevant, and 0 otherwise. Lists contain distinct IDs. Precision@K is $\sum_{i=1}^{K}h_i/K$ and Recall@K is $\sum_{i=1}^{K}h_i/R$. Precision asks how many slots recovered a known positive. Recall asks how many of that reader's known positives were recovered.

DCG@K sums $h_i/\log_2(i+1)$ over ranks. NDCG divides this by the DCG of an ideal list with all available hits first. AP@K sums $h_i\,\mathrm{Precision}@i$ over ranks and divides by $\min(K,R)$. MAP@K averages AP over evaluated readers. The experiment also macro-averages precision, recall and NDCG. Catalogue coverage is the fraction of catalogue IDs appearing in any list. Diversity averages one minus metadata cosine similarity over within-list book pairs. Two lists can recover the same number of positives and still differ in hit positions or diversity.

### Experiment procedure

The preprocessing pipeline creates seeded, disjoint per-user train,
validation, and test split files. All models are fit from `train.csv` only.
Validation chooses hybrid weights; `test.csv` is read only for final method
comparison. Rated/read books are excluded from served recommendations.

Run after supplying Book-Crossing data and running the preprocessing pipeline:

```powershell
python -m ai.evaluation.recommendation_experiment --k 10
```

The command writes actual, reproducible `recommendation_metrics.json` to the
exports directory. On large catalogues it samples up to 500 eligible users
with the supplied seed while ranking against the full catalogue. The report
records cohort size, dataset hashes, seed, split sizes, and the selected
weights. It reports Precision@K, Recall@K, NDCG@K, MAP@K, catalogue coverage,
and content-based intra-list diversity for popularity, content, collaborative,
and hybrid approaches. Pass `--maximum-users 0` to evaluate every eligible
user, at substantially higher compute cost.

For Book-Crossing, model fitting uses all 821,092 train interactions. Validation
uses a seeded 500-user cohort to select hybrid weights; the final report uses
a separately seeded 500-user test cohort sampled from 11,517 eligible users.
Every recommendation ranks against all 271,064 catalogue items and excludes
that user's training interactions. The per-user split is randomized because
the source has no dates, and is disjoint at the user/book interaction level.

## Book-Crossing evaluation (2026-12-02)

The actual 500-user test-cohort results are saved in
[`docs/recommendation_evaluation_2026-12-02.json`](recommendation_evaluation_2026-12-02.json).
They were generated from the supplied source files with split seed 42, after
excluding unrated titles from popularity evidence and using at least ten
ratings as the default Bayesian prior strength.

| Method | Precision@10 | Recall@10 | NDCG@10 | MAP@10 | Catalogue coverage | Diversity |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Popularity | 0.00020 | 0.00200 | 0.00100 | 0.00067 | 0.000063 (0.0063%) | 0.6627 |
| Content | 0.00740 | 0.04225 | 0.02703 | 0.01850 | 0.013270 (1.3270%) | 0.5295 |
| Collaborative | 0.00260 | 0.01850 | 0.01128 | 0.00823 | 0.001649 (0.1649%) | 0.8646 |
| Hybrid | **0.00840** | **0.05365** | **0.03053** | **0.01994** | 0.011407 (1.1407%) | 0.6037 |

Validation selected hybrid weights of **0.4 content, 0.4 collaborative, and
0.2 popularity**. On this test cohort, the hybrid led the individual methods
on the four ranking metrics. Content had the highest catalogue coverage among
individual approaches; collaborative filtering had the highest diversity.
Popularity was weak: its mostly shared global ranking had very low coverage
after each user's training history was excluded. These measurements apply to
this sample and split; they do not establish statistical significance or
future-user performance.

The source has 1,031,190 cleaned interactions (383,858 explicit ratings and
647,332 zero-valued implicit events), no genre assignments, and no timestamps.
Positive test targets are explicit ratings of at least 8 on the 0–10 scale;
zero-valued events act only as weak positives in collaborative training. The
JSON report records source-file hashes, split sizes, user cohort, and seed.

The project venv lacked SciPy, scikit-learn, and seaborn. With
`PIP_NO_INDEX=1`, pip first reported no candidate distributions. After clearing
that setting and selecting `https://pypi.org/simple`, pip could not connect
because the configured proxy refused the connection (`WinError 10061`). The
evaluation used SciPy and scikit-learn installed for system Python 3.13 and the
venv's matplotlib through a temporary `PYTHONPATH` overlay. Seaborn is declared
but is not imported by the preprocessing/evaluation path. No dependency was
silently skipped.

For a network-enabled shell, install the missing packages with:

```powershell
$env:PIP_NO_INDEX = $null
python -m pip install --index-url https://pypi.org/simple "scipy>=1.12,<2.0" "scikit-learn>=1.5,<2.0" "seaborn>=0.13,<1.0"
```

For offline installation, download compatible wheels on a connected machine
with `python -m pip download --only-binary=:all: --dest wheelhouse scipy scikit-learn seaborn`,
copy `wheelhouse`, then install using
`python -m pip install --no-index --find-links wheelhouse scipy scikit-learn seaborn`.

## Limitations

- Book-Crossing has no interaction timestamps, so its seeded holdout is not a
  chronological simulation. The split manifest documents this limitation.
- The default SVD is an offline model and should be persisted/versioned before
  production-scale serving.
- Sparse readers and unseen users correctly receive fallback results rather
  than unreliable collaborative predictions.
- Book-Crossing supplies no genres or book descriptions; content scores use
  titles, authors, publisher and other available text only.
- The dataset loader accepts the standard `BX-Book-Ratings.csv` filename.
- Python dependencies must be installed before evaluation. If pip is run with
  `PIP_NO_INDEX=1`, first use a network-enabled shell with that variable unset
  and install the listed SciPy, scikit-learn, and seaborn requirements. For an
  offline machine, download compatible wheels on a connected machine using
  `python -m pip download --only-binary=:all: --dest wheelhouse scipy scikit-learn seaborn`,
  copy the wheelhouse, then install with
  `python -m pip install --no-index --find-links wheelhouse scipy scikit-learn seaborn`.
