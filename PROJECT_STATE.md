# Project state

AIrHack 2026 · 11 December 2026 · Asia/Karachi

- **Level 3 features verified on dataset 70dd6797b156.** The original organizer CSV contains all 154 passages in UTF-8. The 30-question practice CSV resolved all expected IDs. Runtime uses the original files. The provisional PDF-derived index was discarded.
- **Checks completed.** 48 automated tests passed. Bandit found no unsuppressed issues. The pinned application runtime audit found no known advisories. The broader supplied environment reported four advisories for its inherited `orjson` distribution. See [Security](SECURITY.md).
- **Retrieval.** Offline CPU GTE and the hybrid index ran on the full original dataset. Practice cards matched an expected source in the first three for all 20 answerable cases. All 26 factual practice answers passed exact citation verification. A 50-case independent suite and a 14-case holdout/regression suite were also run. See [Evaluation](EVALUATION.md).
- **Deployment.** Streamlit runs on loopback and an ngrok HTTPS tunnel was verified in a separate mobile-sized Chrome session. The public URL is recorded in the local submission sheet. Local admin login and logout were verified. Leave the laptop and tunnel running through the 16:00 judging window.
- **Update and rollback.** Add/edit, upload validation, version hashing, incremental embedding reuse, atomic activation and rollback passed automated checks. The organizer’s actual v2 file was unavailable at the release check. Activate it from Admin when it arrives.
- **Remaining submission details.** The four team names are in the local submission sheet. Confirm semesters before sending the official submission. The organizer accepts submissions from 12:00 to 13:00.

## Recovery

Run `.\.venv\Scripts\python.exe -m streamlit run app.py` from this project directory for local access. To restore the public connection, run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start.ps1 -Public -Provider Ngrok`. The local organizer files and operator credentials are excluded from Git. See [README](README.md) for dataset replacement and startup.
