# Final submission review

The Windows web and API demonstration has local integration evidence, including recommendations and real CPU OCR. The Flutter client has widget and HTTP integration evidence. A public deployment and a signed iPhone demonstration still require operator verification.

## Verification

| Check during finalization | Result |
|---|---|
| Complete pytest suite with the real front cover and project model cache | 59 passed in 83.29 s. Paddle issued one warning about the optional ccache tool. |
| Flutter static analysis | No issues reported. |
| Flutter suite with the backend interpreter and a Hobbit PNG supplied to the contract test | 10 passed. The Dart client exchanged real requests with an isolated Flask server, including recognition and confirmation. |
| OpenAPI inventory | All 21 documented method/path pairs matched the Flask API map after normalizing path parameter syntax and excluding implicit HEAD/OPTIONS. This checks route coverage; the functional tests exercise payload behaviour. |
| PostgreSQL and dependencies | The configured database reported Alembic head `851df492cc71`. `pip check` reported no broken installed requirements. |
| Coverage evidence | The archived Phase 8 pytest run measured 1,910/2,363 statements (80.83%) across AI, controllers, models, repositories and services. Standalone evaluation scripts ran outside that collector. The final 59-test run did not collect a new coverage percentage. |

[Phase 8 evidence and reproduction commands](phase8_evaluation.md) · [Per-file coverage](phase8-coverage.md) · [Mobile integration test instructions](../mobile/README.md)

## Repository findings

| Area | Finding and consequence |
|---|---|
| Organization | Web and API blueprints share discovery, reader and recognition services. Flask configuration, ORM mappings, migrations, offline experiments and Flutter UI have distinct directories. Some small administrative CLI operations access ORM objects directly. |
| Duplication | The offline experiment has a vectorized candidate normalization and ranking path alongside the online hybrid implementation. This saves repeated scoring during weight selection but creates a parity risk when either path changes. The three Windows wrappers also repeat their short environment checks. Neither requires a release-time refactor. |
| Dependencies | Matplotlib is imported for EDA. Seaborn is declared but has no direct Python import in the checked application or experiments. pytest and pytest-cov share the base requirements with runtime packages. Windows job management uses the platform-specific pywin32 dependency. No dependencies were removed. |
| Configuration and security | Hosted settings explicitly select production, use host and proxy restrictions, and enable secure cookies in public mode. Browser write routes use CSRF and private API routes require bearer tokens. Git's tracked-file inventory contained no local `.env`, private signing files in the checked common formats, virtual environment or build tree. This was a configuration and source review, not a penetration test or historical secret audit. |
| Deployment readiness | The installed PostgreSQL cluster reported the current migration, but Windows still showed wildcard IPv4 and IPv6 listeners on port 5432. The secure launchers refuse that configuration. An administrator must apply the loopback setting and restart the service. Hosting was previously exercised against a separate loopback-only PostgreSQL cluster. Public ngrok connectivity, signing credentials and device TLS remain unverified. |
| Git handoff | The working tree includes pending Phase 8 evaluation evidence, Windows hosting changes and final documentation. Several files are untracked, so exporting only the current commit would omit parts of the submission. Review `git status --short` before selecting the intended files for a submission commit. Raw datasets, local credentials, caches and private build material belong outside the submission. No commit, tag or push was performed during finalization. |

## Scope and known limitations

- **Recommendations.** Training on request suits a small demonstration catalogue. The full-dataset results describe one seeded holdout without timestamps. The application has schema for model versions and recommendation feedback; automated model publication, delivery history and a reader feedback workflow remain unfinished.
- **Recognition.** CPU OCR and ISBN lookup search the local catalogue. There is no external metadata lookup or CLIP cover index. Same-author matches and tied editions require human review. Evaluation used one physical-cover photograph with transformations plus four digital covers. There is insufficient evidence for a population accuracy estimate.
- **Administration.** Administrators can maintain catalogue entities and view basic statistics. Dataset preprocessing, demo import and role promotion are operator commands. A browser-based user-management console and dataset upload workflow remain outside the implemented admin interface.
- **Mobile.** Windows tests cover permission denial, cancellation, preview, upload, confirmation and session handling. Physical camera capture, actual iOS Keychain behaviour, signed TestFlight installation and device-to-public-backend connectivity still need a device run.
- **Public operations.** There is no dedicated login or OCR rate limiter, background recognition queue, automated backup, centralized monitoring or production load benchmark. A scan timeout can leave a completed server record. Repeating the upload creates a new scan.

For the diploma demonstration, the browser, recorded evaluation and client contract tests can all be presented locally. Schedule a live phone demonstration only after verifying the signed build and its connection. [Presentation outline](diploma_presentation.md)
