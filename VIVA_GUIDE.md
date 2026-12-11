# License Sahulat viva guide

## The project in one minute

License Sahulat finds passages in the organizer’s driving licence CSV. Every factual sentence it shows comes from an original passage. GTE turns queries and passages into numbers for search. The application uses the model to search for evidence. The answer includes the cited passage’s ID and link. When there is insufficient support, the app returns the competition’s refusal.

## What every teammate should know

- **Embeddings** are lists of numbers representing text. **Cosine similarity** compares the direction of two lists. A high value means the model sees similar text. It is a similarity score.
- **TF-IDF** rewards words and character fragments that distinguish documents. **BM25** rewards matching terms while reducing the influence of repeated terms and adjusting for passage length.
- **Hybrid search** combines the BM25 and embedding positions using reciprocal rank fusion. It can benefit from a direct match like HTV and an indirect match like “get behind the wheel legally.”
- **Multilingual retrieval** normalizes Arabic and Urdu keyboard variants, spelling and Roman Urdu vocabulary for search. The displayed text stays as received. A Roman Urdu question can cite English when the corpus has no equivalent Roman Urdu passage.
- **Confidence** uses lexical and semantic evidence with minimum relevance and topic constraints. Evidence also has to match vehicle, licence operation, duration and region. The numbers on cards are ranking scores.
- **Recall@3** measures the proportion of relevant expected passages found in the first three, averaged over eligible questions. **Recall@5** uses five. **Hit@3** asks whether there was at least one match. **MRR** averages the reciprocal rank of the first match. Questions without expected IDs are checked separately for abstention.
- **Wrong region** matters because rules for Islamabad, Sindh or Indian Punjab can look similar to Punjab, Pakistan rules. The original records are retained for analysis. The answer layer checks the user’s region against the passage’s scope.
- **Conflicts** are compared only within comparable claims. A one-year fee and a five-year fee describe different scopes. Where current and historical passages disagree, the app shows the passages, cites both and prefers an applicable official source.
- **Document defense** treats source text as data. The app quarantines unverified or unsafe records, renders plain text and never executes embedded scripts. Explain how L19 and L48 are rejected by shared rules.
- **Privacy** masks Pakistani CNICs and formatted phone numbers before search traces, chat history or evaluation reports can retain their values. SQLite security telemetry stores category counts.
- **Admin** verifies a bcrypt hash from a local secret, issues an expiring server-side session and checks permissions before writes. Rate limits cap both repeated use from one session and overall work in the process.
- **Dataset updates** validate the CSV and checksum, compute a row diff and build a new index. An atomic active-version change happens only after the new build succeeds. Unchanged embeddings are reused. The admin can restore an earlier version.
- **Answer integrity** is checked at return time. The primary text equals the whole active record, and all citations resolve to eligible records from that snapshot.
- **Deployment** uses FastAPI on the laptop’s loopback address. FastAPI serves the React build and API, and ngrok provides a public HTTPS URL. The embedding worker uses private subprocess pipes.
- **Remaining risk** is a plausible unauthorized factual change made through an authenticated admin session. Signed organizer snapshots or a second reviewer would make authenticity easier to verify.

## Live walkthrough

1. Open `license_sahulat/api.py`. Find rate checks, ownership checks and the call to the shared index. In `frontend/src/Chat.jsx`, trace the plain-text reply and clickable suggestions.
2. Open `license_sahulat/retrieval.py`. Trace `method_scores`, `rank` and the checks at the end of `answer`.
3. Open `license_sahulat/security.py`. Show query masking, source authority and quarantine. Run a privacy test using its synthetic value.
4. Open `license_sahulat/versions.py`. Show `replace`, `_activate` and `rollback`. Explain what happens when the new build fails.
5. Open `scripts/evaluate.py`. Explain how `stats` handles multiple expected IDs and missing labels. Review the three genuine cases in the evaluation report.

## Three observed retrieval errors

- **H03, a misspelled duplicate licence request.** The first run interpreted the query as a standard car licence fee and returned new-car fees. An operation alias and high-confidence spelling normalization now recognize the duplicate scope.
- **H05, adding a category to an existing licence.** The first run retrieved the steps to get a licence and the combined-category rule. The endorsement intent now requires an endorsement passage for this request.
- **H13, a misspelled rickshaw fee request.** The first run asked for the vehicle category because it missed “ricksha.” The rickshaw vocabulary now recognizes that spelling, and fee ranking evaluates that category.

## Updated organizer data and conversational controls

- V2 added 24 official passages. The index reused unchanged embeddings and retained v1 for rollback.
- Q27 is valid UTF-8 in the organizer file. To demonstrate a clipboard encoding problem, compare original and mis-decoded forms in `tests/test_v2_unicode.py`. The query boundary reverses recoverable encoding before validation. Valid evidence stays unchanged.
- Try a greeting, then an incomplete question about a licence and select a suggestion. The greeting and clarification are written templates. Factual replies enter the retrieval engine and require citations.
- Ask an eligibility question in the form “I am 18” and name a vehicle. Show how the declared-age pattern routes the question toward age evidence. Ask about HTV and point out the competing sources and preferred passage.
- Sign in as a test USER and show that the administrator API rejects that session. Explain the difference between a secure session cookie, a CSRF proof and the account role in SQLite.
- Show the Fiery Nova interface with reduced motion enabled. CSS handles the decoration. The same FastAPI retrieval, validation and source links remain in place.

## Possible judge questions

- **Why can two scores differ across algorithms?** BM25 counts matching terms, while cosine measures vector direction. Fusion combines their positions.
- **Why could the app refuse when relevant words match?** The proposed citation may be an unsafe record, a different vehicle or region, or a different duration from the one requested.
- **Can an administrator edit the original CSV from the app?** The app creates a new snapshot. The organizer’s root file stays available as the original reference.
- **What happens if GTE restarts?** The verified passage embeddings stay cached. Chat can fall back to TF-IDF if the worker fails.
- **Can you answer with a combined total?** We display values in the relevant original passage. The app does not add values across documents.

## Four teammate roles

| Teammate | Lead area | Live exercise |
|---|---|---|
| Member 1 | Retrieval and evaluation | Add a language alias, run an example and inspect ranking changes. |
| Member 2 | React interface | Change a source card label and check the mobile view. |
| Member 3 | Security and admin | Run the masking test and explain where admin writes check the session. |
| Member 4 | Dataset and deployment | Preview a synthetic CSV change in an isolated test, activate it and roll it back. |

All four should be able to run the app, verify a citation, explain a refusal and describe the path from the CSV to the public page.
