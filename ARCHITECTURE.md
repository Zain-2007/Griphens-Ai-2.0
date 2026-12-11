# Architecture

```mermaid
flowchart LR
    Browser[React browser] --> Ngrok[Ngrok HTTPS]
    Ngrok --> API[FastAPI and production React bundle]
    API --> Chat[Input, conversation, and retrieval]
    API --> SQL[SQLite accounts, sessions, and conversations]
    API --> Admin[Authorized version and user management]
    Chat --> Index[Immutable TF-IDF, BM25, and hybrid index]
    Index --> Worker[Pinned offline embedding worker]
    Admin --> Snap[Original CSV snapshots and cached embeddings]
    Snap --> Index
```

FastAPI validates cookie sessions, origin and CSRF proof on write requests. Guests receive an expiring session and can chat without persisting conversation history. SQLite links saved chats to account IDs. Every saved-chat read, update, and delete uses the account and conversation together.

The query boundary repairs reversible UTF-8 mojibake, validates Unicode, applies privacy masking and rejects unsafe requests before intent detection. Deterministic social responses and clarifications have no citations and make no factual licence claims. The React chat renders suggestions as buttons. Factual requests pass to reusable retrieval code with conversation scope, then return exact organizer passages and eligible citations. Urdu uses browser RTL direction and an Urdu font fallback.

CSV ingestion accepts UTF-8 with or without a BOM. Repair occurs on the runtime representation and preserves the original file and SHA-256. Search-only Unicode normalization merges common Urdu and Arabic character variants. GTE passage hashes derive from the sanitized text, so changed effective text receives new embeddings.

The v2 update staged a new index with 24 additional passages and reused unchanged embeddings. SQLite records version changes before the in-memory pointer changes. Existing requests retain their previous immutable index, and v1 remains available for rollback. The evaluation program uses the private practice inputs and persists summary metrics for the active version.

When a question states the applicant’s age, the intent layer routes ordinary eligibility questions toward minimum-age passages. Exact fee and duration requests retain their own scope. A mixed learner and international request can ask the visitor to pick a permit type. Source links remain visible beside their dates and scores.

The browser builds the orb and atmospheric layers from CSS. Ember positions, sizes and timing are assigned when the decorative component mounts. The layers ignore pointer events, mobile displays cap particles, and reduced-motion mode hides the moving particles. Dashboard bars render measured evaluation scores and dataset counts from the admin API.
