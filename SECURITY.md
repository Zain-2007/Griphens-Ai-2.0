# Security

- FastAPI enforces same-origin mutations, per-session CSRF proofs and expiring HttpOnly cookies. Public cookies are Secure with SameSite=Lax. Login and signup are bounded by rate limits and bcrypt concurrency.
- SQLite stores bcrypt hashes and session-token digests. Public signup creates USER accounts. The administrator is provisioned from a local password hash. Disabling a user revokes their sessions.
- Admin endpoints check the ADMIN role before serving or mutating records, users and versions. Owner-scoped queries protect conversations. Administrative metrics are aggregates and audit events contain action categories.
- Request bodies and uploads are bounded. CSV import validates shape and checksums. Data files, SQLite, secrets and embedding model artifacts reside outside publicly served assets. Legacy recovery is available through Git.
- Queries are repaired before Unicode and injection checks. CNIC and phone values are masked before embedding and persistence. Unsafe document passages are quarantined. React renders user and source text as text and restricts citation links to HTTP or HTTPS.
- Source authority, region, historical labels, conflict grouping and exact record text are checked in the shared retrieval system. Origin checks, CSRF and a content security policy apply to the production FastAPI server. The tunnel’s request inspection is disabled.

## Remaining operational risk

A trusted operator could upload a plausible false statement that points to an existing official domain. Use organizer-provided files, inspect previewed changes, compare hashes when organizers provide them, and retain rollback snapshots. Signed organizer datasets or a second reviewer would further reduce this risk.

## Audits

Use `python -m bandit -q -r license_sahulat scripts`, `pip-audit -r requirements-lock.txt --no-deps --disable-pip`, and `npm audit` in `frontend`. The production lock excludes the inherited `orjson` distribution reported by the earlier broad environment audit.

The release checks cover expiration and rotation, every administrator route, owner-scoped chat history, HTTPS cookie flags, origin and CSRF rejection, punctuation handled as data, invalid dataset uploads, rollback, credential-request refusal, and CNIC and phone masking before storage. The signup browser check runs against an isolated database.
