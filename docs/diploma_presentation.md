# Diploma demonstration outline

Allow about 12 minutes. Use one reader account throughout so the examiners can follow a single book from discovery to a shelf. Keep the saved evaluation report open before starting.

| Time | Slide or live action | What to show and explain |
|---|---|---|
| 0:00–0:45 | 1. The reader's problem | Show a physical cover. A reader may remember the artwork but lack the exact edition, and a long catalogue gives little guidance on what to read next. |
| 0:45–1:30 | 2. The proposed solution | Show the landing page. Trace the reader's two entry points: search for a title or scan a cover. Recommendations reflect explicit preferences and interactions. |
| 1:30–2:30 | 3. Architecture | Use the diagram in the technical report. Follow one request from Jinja or Flutter through a Flask controller, shared service and PostgreSQL. Point out the separate offline evaluation pipeline. |
| 2:30–4:00 | 4. Recommendation algorithms | Show Bayesian rating shrinkage, cosine similarity to liked books and SVD reconstruction. Explain the validation-selected blend of 0.4 content, 0.4 collaborative and 0.2 popularity. Ask what evidence is available for a new reader. |
| 4:00–5:30 | 5. Computer vision | Upload the Hobbit front cover. While CPU OCR runs, explain preprocessing, line matching and ISBN checks. Review the candidates, confirm the edition and show that the reader still controls the shelf action. |
| 5:30–7:30 | 6. Web application | Search by author, open the book, save a favourite and mark it as read. Show Library, select a preferred genre and view Top 5. Point to one explanation and the exclusion of completed books. |
| 7:30–9:00 | 7. iOS application | On a verified build, sign in with the same account, open the synchronized shelf and retrieve Top 10. Show photo selection or capture, preview and explicit upload. A device run requires a reachable HTTPS backend. |
| 9:00–11:00 | 8. Testing and evaluation | Show the four-method table for 500 held-out readers. The hybrid recovered 42 known positives in 5,000 slots. Content reached more editions; SVD produced more diverse lists. Show the real OCR crop result and the tied editions. Explain why one photo cannot establish general accuracy. |
| 11:00–12:00 | 9. Future development | Prioritize a labelled multi-camera photo set, persisted model versions and measurement of request latency under load. Explain which evidence would justify adding CLIP or changing hybrid weights. |

## Rehearsal and fallbacks

- Sign in with a demonstration account. Verify the catalogue contains the chosen edition, load the OCR cache, open the report and confirm `/health`. Keep credentials and environment files off the projector.
- Verify the actual iPhone build, permission prompt, network path and camera before scheduling a device segment. If hardware or signing is unavailable, show the Flutter widget and Dart-to-Flask tests and label this segment as Windows-based client verification.
- If OCR takes too long, show the saved line scores and edition candidates from the recorded experiment. Label these as recorded results and return to the live request if it finishes. If the edition is missing, show the empty result or leave the scan unconfirmed.
- Distinguish the twelve curated demo editions from the 271,064-book evaluation catalogue. Demonstrate interface behaviour on the former and report measured retrieval quality on the latter.

[Architecture diagram](technical_report.md) · [Evaluation tables](phase8_evaluation.md) · [Raw OCR observations](phase8_cover_results.json) · [Deployment and shutdown](local_deployment.md)
