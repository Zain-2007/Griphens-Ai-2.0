# Architecture

```mermaid
flowchart LR
    P[Citizen browser] --> T[HTTPS tunnel]
    T --> S[Streamlit on loopback]
    O[Operator on localhost] --> S
    S --> G[Input checks and session limits]
    G --> I[Immutable retrieval snapshot]
    I --> K[TF-IDF and BM25]
    I --> W[Pinned offline embedding subprocess]
    K --> R[Hybrid ranking and source eligibility]
    W --> R
    R --> A[Exact passage and attributed sources]
    S --> V[Authenticated version management]
    V --> D[SQLite version, audit and metrics]
    V --> F[Versioned CSV and embedding cache]
    F --> I
```

`app.py` handles navigation, chat state and source rendering. `license_sahulat/service.py` constructs the shared service. Streamlit calls it in process, keeping the public surface limited to Streamlit. The separate model environment is reached over private subprocess pipes, with one worker and a four-item batch limit. It listens on no network port.

`dataset.py` validates and preserves organizer records. `language.py` builds normalized search text with Urdu character variants, Roman Urdu aliases, spelling variants and common licence abbreviations. TF-IDF combines word and character features. BM25 and cosine similarity produce independent rankings. Reciprocal rank fusion combines BM25 with character evidence and the embedding ranks. Context checks apply licence operation, vehicle category, region, duration and purpose before sources become eligible for an answer.

`conflicts.py` groups comparable claims by measure, licence operation, location, vehicle scope, period and component. Preference goes to current, applicable official sources, ordered by update date. When only non-official sources are applicable, the warning names the preferred source’s authority. Conflicting passages retain their text and dates. Document defenses classify unknown or unsafe sources before they appear in an answer.

`versions.py` hashes each uploaded CSV, validates it, builds a candidate index and records the active checksum in a transaction. Unchanged embedding inputs are keyed by model revision and content. A failed build leaves the current index available. Requests already holding a previous snapshot can finish safely. Chat clears its displayed history on a dataset version change. Audit records capture actions and counts. User prompts remain in a limited, masked session history.

The evaluator reads an explicit test CSV and runs retrieval outside the citizen app. It compares raw ordering, safe ordering and the final answer cards. Metrics and reports contain masked query text or aggregate counts.
