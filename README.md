# GRIPHENS AI 2.0 · License Sahulat

License Sahulat is Team Griphens’ driving licence guide for Punjab, Pakistan. It searches the organizer’s CSV in English, Urdu and Roman Urdu. Each factual reply reproduces the original passage and identifies its source, date and jurisdiction. The app runs without a generative model or an external inference service.

## Run on Windows

Copy the original organizer files into the repository root as `license_kb.csv` and `test_queries.csv`. The chat uses the first file. The second is for evaluation. The organizer files and Hugging Face weights are excluded from Git.

From this directory, use the supplied environments.

~~~powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
~~~

Open [localhost:8501](http://127.0.0.1:8501). To install the runtime into a separate Python 3.14 environment, use `requirements-lock.txt`. `requirements-dev.txt` adds test and audit commands. `requirements-embeddings.txt` documents the separate model environment. Use the CPU PyTorch wheel for the embedding environment.

On a new Windows checkout, create the following environments before running the app.

~~~powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
py -3.14 -m venv .venv-gte
.\.venv-gte\Scripts\python.exe -m pip install -r requirements-embeddings.txt --extra-index-url https://download.pytorch.org/whl/cpu
~~~

GTE uses the existing local snapshot at revision `a9af15a6372d7d6b25e9fb07c2ccb9e1fe645644`. Its first full index takes several minutes on the competition laptop. Subsequent starts reuse the disk cache. If the worker is unavailable at startup, chat uses TF-IDF. For an explicit keyword-only run, set `GRIPHENS_MODEL=keyword` in `.env`.

## Admin

Run the interactive password setup locally. Restart Streamlit after setting the password.

~~~powershell
.\.venv\Scripts\python.exe -m scripts.new_admin
~~~

The competition laptop already has a generated operator credential protected by Windows DPAPI. The same Windows user can copy it to the local clipboard.

~~~powershell
$protected = Get-Content -LiteralPath '.runtime\operator-admin.dpapi' | ConvertTo-SecureString
(New-Object System.Net.NetworkCredential('admin', $protected)).Password | Set-Clipboard
~~~

Open the Admin page on localhost and sign in. Upload `license_kb_v2.csv`, review the checksum and record changes, then activate it. The same page accepts a local file with that name at the project root. Use **Restore selected version** to revert a previous version. The active version and evaluation summaries are tracked in local SQLite. The original organizer CSV remains separate.

If v2 removes passage IDs referenced by the original practice set, use the organizer’s revised practice file for a matched benchmark. Evaluation exits with the affected question ID when an expected passage is absent.

## Verify

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.check_model gte
.\.venv\Scripts\python.exe -m scripts.evaluate --output .runtime/evaluation-practice.json
.\.venv\Scripts\python.exe -m scripts.evaluate --queries tests/unseen.csv --suite unseen --output .runtime/evaluation-unseen.json
.\.venv\Scripts\python.exe -m bandit -q -r license_sahulat scripts app.py
.\.venv\Scripts\python.exe -m pip_audit -r requirements-lock.txt --no-deps --disable-pip
~~~

## Run a live session

Streamlit binds to loopback. The tunnel exposes the chat and the authenticated admin entry page over HTTPS.

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start.ps1 -Public -Provider Ngrok
~~~

Use `-Provider Cloudflare` for an available Cloudflare Quick Tunnel. The start command verifies the public health route. `node scripts/smoke-browser.mjs PUBLIC_URL` checks the site in a fresh Chrome profile at a 390-pixel viewport. Ngrok’s first visit may show a **Visit Site** button. Keep the laptop and tunnel running to preserve the live URL.

Stop the services after the competition with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/stop.ps1`.

See [Architecture](ARCHITECTURE.md), [Security](SECURITY.md), [Evaluation](EVALUATION.md), [Project state](PROJECT_STATE.md), and [Viva guide](VIVA_GUIDE.md).
