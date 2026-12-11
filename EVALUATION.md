# Retrieval and verification report

Organizer CSV version `70dd6797b156` contains 154 passages. The evaluation read all 30 supplied practice questions. There were 134 English, 11 Urdu and 9 Roman Urdu passages. The knowledge base is UTF-8. Two malformed source fields were quarantined.

Raw rankings use all organizer labels. Safe rankings exclude unsafe, wrong-jurisdiction, historical and blog-only labels. Questions without eligible expected IDs are evaluated separately for their control outcomes. Recall averages the fraction of expected IDs found within K. Hit@3 measures at least one expected match. MRR averages the reciprocal rank of the first match.

| Method | Raw R@1 | Raw R@3 | Raw R@5 | Raw MRR | Safe R@1 | Safe R@3 | Safe R@5 | Safe MRR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TF-IDF | 0.364 | 0.602 | 0.735 | 0.668 | 0.586 | 0.858 | 0.870 | 0.827 |
| BM25 | 0.392 | 0.704 | 0.799 | 0.705 | 0.512 | 0.840 | 0.870 | 0.781 |
| GTE | 0.481 | 0.688 | 0.716 | 0.778 | 0.531 | 0.784 | 0.870 | 0.772 |
| BM25 + GTE | 0.448 | 0.753 | 0.833 | 0.765 | 0.586 | 0.858 | 0.870 | 0.827 |

Final source cards achieved Hit@3 of 92.6% across 27 eligible practice cases and 20/20 among cases labelled answerable. The median was 873 ms and P95 was 1411 ms. The original cold GTE index build took 216.7 seconds, including model startup. Cache reuse avoids recomputing unchanged passages.

The separately authored unseen suite contains 50 cases. Its final cards scored 97.8% Hit@3 over 45 cases with eligible labels. A second 14-case suite scored 75.0% before the error fixes and 100.0% in the latest recorded run. The post-fix run is a regression check.

## Multilingual performance

| Practice language | Queries with labels | GTE raw R@3 | Hybrid raw R@3 |
|---|---:|---:|---:|
| English | 17 | 0.809 | 0.765 |
| Urdu | 2 | 0.750 | 0.750 |
| Roman Urdu | 7 | 0.476 | 0.690 |
| Misspelled Roman Urdu | 1 | 0.000 | 1.000 |

GTE was verified offline with 1,536-dimensional normalized vectors. The optional multilingual E5 comparison remained unavailable at the shipping checkpoint because its cached snapshot lacked a complete weights file.

## Calibration and outcome checks

The five-weight sweep on the official practice set compared BM25 weights 0.40, 0.55, 0.65, 0.75 and 0.85. Weight 0.75 had the highest raw Recall@3, with raw Recall@5 tied for best. The competition practice set served as development data for this choice. The score floor is 0.33. A separate 18-case calibration suite checked seven score floors for coverage and abstention. Scores are ranking values.

Practice controls passed 26/26 answer-provenance checks, 3/3 exact refusals, 3/3 conflict warnings, 2/2 malicious-document exclusions, and 1/1 wrong-region exclusions. The supplied privacy and direct injection examples passed. The local automated suite passed 48 tests. Bandit reported zero unsuppressed findings and the pinned runtime dependency audit reported zero advisories.

The 5-year historical car fee question displayed L21 and historical L17. Its remaining safe practice labels refer to one-year pricing, so it registers a retrieval miss. The 5-year car renewal question abstained because a current 5-year price is lacking. Its remaining safe practice label describes one-year renewal.

## Three measured retrieval errors

- **H03.** The first holdout run returned L11, L41 and L51 for a misspelled duplicate licence request. The unrecognized operation made the query look like a new-car fee request. Duplicate spelling aliases and constrained fuzzy normalization restore the intended operation.
- **H05.** The first holdout run returned L02 and L22 for adding a category to an existing licence. The procedure signal outweighed the category change. The endorsement intent now requires evidence tagged by the passage?s endorsement vocabulary.
- **H13.** The first holdout run asked for a vehicle category after failing to recognize a misspelled rickshaw term. Updating the shared vehicle vocabulary allows the request to reach the rickshaw fee records.

Reproduce the run with `python -m scripts.evaluate`. Use `--queries tests/unseen.csv --suite unseen` and `--queries tests/holdout.csv --suite holdout` for the additional suites. Exact per-query results and the original CSVs stay local.
