# Project state

Competition day is 11 December 2026, Asia/Karachi. Active workspace is AIrHack2026.

- Read the official problem statement and confirmed the three levels, 11:30 AM update, 1 PM code freeze and 4 PM live-link requirement.
- Initialized a fresh local Git repository using the team as checkpoint author.
- Implemented CSV validation, extractive TF-IDF and a Streamlit chat interface in the initial Level 1 scope.
- Recovered 154 passages and 30 practice rows from the organizer PDF drawing operations. Reordered Urdu glyph runs and retained the original passage glyph runs in the recovery manifest. Byte-exact equivalence to the unavailable original CSVs cannot be established.
- Level 1 passed 24 automated tests and three chat/citation smoke checks with the recovered organizer data. Public deployment and official submission are pending.

Run from the repository root with `..venvScriptspython.exe -m streamlit run app.py`. Place the organizer’s `license_kb.csv` and `test_queries.csv` at the repository root. The practice file is evaluation-only.
