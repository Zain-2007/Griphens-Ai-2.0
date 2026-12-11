# Project state

AIrHack 2026 · 11 December 2026 · Asia/Karachi

- **Production** · React and Vite are served by FastAPI on port 8501. The same ngrok hostname forwards to the new application. The earlier verified release remains in the `streamlit-recovery-20261211` Git tag.
- **Dataset** · Organizer v2 `bb8a035028dc` is active. It contains 178 passages, with 24 additions, zero modifications and zero removals. Three malformed source fields are quarantined. V1 remains available from the administrator’s version history.
- **Unicode** · Both organizer KBs and the practice CSV are valid UTF-8. The Q27 source row is intact. The ingestion and query boundary can recover reversible Windows-1252 and Latin-1 mojibake in memory. Every Urdu passage and official Urdu query was covered by regression tests. The original files remain unchanged.
- **Chat** · Deterministic social responses, scoped clarification buttons, reusable conversation context and GTE hybrid retrieval run without generative inference. Authentication supports guests, registered users and locally provisioned administrators. SQLite stores owner-scoped, privacy-masked conversations.
- **Verification** · See [Evaluation](EVALUATION.md) for practice, unseen, and v2-specific results, and [Security](SECURITY.md) for audit scope and remaining risks. The submission sheet stays local because its roster is separate from the code release.

Restart production from the workspace root with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start.ps1 -Public -Provider Ngrok`. Build the frontend with `npm.cmd --prefix frontend run build` after UI edits. Use the administrator’s version history to restore a previously indexed CSV. Keep the laptop and tunnel running through the 16:00 judging window.
