# Security

- Citizen input is capped at 500 characters in the UI and in the retrieval service. The service handles empty input, strips simple formatting, rejects active markup and controls, and detects common multilingual instruction overrides.
- The worker accepts bounded data batches through local pipes. GTE revision, reviewed custom Python files and configuration are checked locally. Runtime model loading is offline and uses safetensors. The app calls the embedding API only.
- Application telemetry stores event category counts. Session history stores masked text with a fixed length and message count. Phone and CNIC identifiers are redacted before query embedding, reports and history. Citizen requests are never persisted.
- Records are rendered as plain text. The checked source field supplies the enabled link. The citation is a record from the exact active snapshot. Unsafe content and wrong-jurisdiction records may be ranked during offline evaluation and cannot be answer evidence.
- Admin passwords use bcrypt. Configuration comes from an ignored local environment file. Login is limited per Streamlit session and globally, with bounded concurrent hashing. Admin tokens are bound to the server-issued session ID and expire after 30 minutes. Mutation methods check authorization on each call.
- Dataset updates use a fixed-size CSV parser, local hashed file paths, SQLite parameters and atomic version activation. Upload filenames are ignored for storage. The worker, database, model cache and credential file have no public endpoints.
- Streamlit runs with XSRF protection and CORS checks enabled, no public error details and no static file serving. Use localhost for authenticated operator actions. Ngrok request inspection is disabled.

## Biggest remaining risk

An authenticated operator can introduce a plausible false statement with a real-looking official citation. Formatting checks, source trust labels and prompt-injection patterns cannot establish that a claim was supplied by the organizer. For the competition, use organizer files, check the published checksum when available, review row diffs before activation and preserve the previous version for rollback. A longer-lived deployment should require signed organizer snapshots or independent review of content changes.

## Audit notes

Bandit scans application, worker and scripts. The two scoped suppressions cover the worker process launch and its import. The launch uses a fixed interpreter, a fixed module and an allowlisted model key. It uses no shell.

Audit the pinned runtime dependency closure with `pip-audit -r requirements-lock.txt --no-deps --disable-pip`. The broader audit of the supplied environment reports four advisories for the inherited `orjson 3.13.0` distribution. The pinned runtime closure does not require that distribution. Use an isolated environment from the lock for a deployment outside the competition laptop.
