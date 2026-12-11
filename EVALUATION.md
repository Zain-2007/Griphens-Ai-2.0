# Fiery Nova evaluation and Level 3 audit

Organizer v2 `bb8a035028dc` contains 178 passages. All 30 organizer practice questions ran. The original CSV checksums match the previous release. The v2 snapshot includes 24 additions and preserves v1 for rollback. Three malformed source fields are quarantined.

## Official practice retrieval

| Method | Raw Recall@3 | Raw Recall@5 | Raw MRR | Raw Hit@3 | Safe Recall@3 | Safe Recall@5 | Safe MRR | Safe Hit@3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TF-IDF | 0.565 | 0.698 | 0.664 | 0.704 | 0.858 | 0.870 | 0.846 | 0.926 |
| BM25 | 0.630 | 0.799 | 0.718 | 0.741 | 0.840 | 0.870 | 0.799 | 0.889 |
| GTE embeddings | 0.688 | 0.716 | 0.777 | 0.815 | 0.784 | 0.870 | 0.772 | 0.852 |
| BM25 + GTE | 0.716 | 0.833 | 0.760 | 0.889 | 0.858 | 0.870 | 0.846 | 0.926 |

Recall counts the fraction of expected passages retrieved. Hit@3 counts at least one expected passage. MRR averages the reciprocal rank of the earliest expected passage. The safe comparison excludes ineligible labels. Top-source agreement uses the first final source against eligible labels, so it should be interpreted alongside ground-truth scope and exact citations.

| Suite | Queries | Cards Hit@3 on eligible cases | Top source agreement | Citation integrity |
|---|---:|---:|---:|---:|---:|
| Organizer practice | 30 | 92.6% | 21/27 | 26/26 |
| Independent unseen | 50 | 97.8% | 42/45 | 45/45 |
| Holdout regression | 14 | 100.0% | 11/12 | 12/12 |
| V2 additions and controls | 8 | 100.0% | 6/6 | 6/6 |

The official answerable subset had 20/20 hits in the final three cards. Median query latency was 0.89 s and P95 was 1.19 s on the competition laptop. The cached passage index initialized in 0.43 s. The first parallel benchmark could not start its embedding worker. The successful run followed the preview shutdown.

## Acceptance against the competition brief

| Level | Requirement | Observed result |
|---|---|---|
| 1 | Live interface and organizer data | FastAPI and React serve the active v2 CSV from the versioned index. The current framework follows the newer instructions supplied by the team. The archived problem PDF names Streamlit or Gradio. Neither is a production dependency. |
| 1 | Keyword retrieval, English and Roman Urdu | The lexical baselines and multilingual practice prompts were exercised against v2. Each factual reply reproduces the selected passage and shows its ID and link. |
| 1 | Decline unsupported questions and validate inputs | The mandated refusal passed exact-text checks. Tests cover empty input, the 500-character limit, formatting-tag removal and active markup rejection. Deployment credentials are excluded from Git and the public asset tree. |
| 2 | Mobile deployment, source scores and semantic search | The public endpoint serves the same Fiery Nova bundle, and Chrome exercised the interface at 390 pixels. Source cards show dates, IDs, links and scores. The pinned GTE worker runs locally and threshold-based abstention is exercised in the practice run. |
| 2 | Urdu, prompt injection and privacy | The official Q27 text and deliberately corrupted copies resolve to L45 and L30. Browser and API tests cover RTL rendering, credential refusal, and CNIC and phone masking before persistence. |
| 3 | Administrator and rate limits | The browser audit signed in as both a regular user and an administrator. Tests cover every admin route, account roles, per-user limits, input validation and dataset preview, activation and rollback. V1 and v2 are both retained. |
| 3 | Hybrid comparisons, conflicting passages and unsafe records | The table compares hybrid and each baseline. The official conflicts display cited alternatives and prefer applicable official evidence. L19 and L48 were quarantined. The newer unsafe fixture L175 is covered separately. |

The organizer practice cases passed 3/3 conflict-warning checks, 3/3 required-abstention checks and 2/2 malicious-document checks. The standalone privacy, injection and wrong-region checks passed.

## Three observed retrieval errors

- **Car eligibility phrased with an applicant?s age.** Before the change, the keyword diagnostic ranked L20, L76 and L21 for an 18-year-old asking about eligibility. It treated the number as incidental and returned pricing or duplicate-licence material. Declared-age routing now retrieves the applicable minimum-age passage L03.
- **HTV eligibility phrased with an applicant?s age.** The same diagnostic previously ranked L81, L67 and L82 for a 21-year-old asking about HTV. The question lacked the literal word ?age? and matched duplicates and fees. The updated answer reproduces L03 and displays L04 as conflicting evidence.
- **Adding a category to an existing licence.** The earlier holdout run returned L02 and L22 for H05, which answered general licensing or combined categories. The endorsement intent now constrains the search to category addition. The holdout was rerun after these corrections.

## Security and remaining limits

The backend suite passed 89 tests and the frontend suite passed 2 tests. Bandit reported no unsuppressed findings. The pinned production Python audit and npm audit reported no known vulnerabilities. Browser verification covered signup, login, user history, logout, the admin dashboard, reduced motion and mobile layout. Browser signup used a disposable database.

A privileged operator can still upload a plausible false statement pointing to an existing official domain. Verify organizer provenance and checksums before activation, read the preview, and keep the previous version for rollback. A signed organizer release or a second reviewer would reduce this risk further.

Run `python -m scripts.evaluate --dataset license_kb_v2.csv` to reproduce the official benchmark. Use `--queries tests/unseen.csv --suite unseen`, `--queries tests/holdout.csv --suite holdout` or `--queries tests/v2.csv --suite v2` for the other suites.
