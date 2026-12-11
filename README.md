# GRIPHENS AI 2.0 · License Sahulat

Team Griphens’ Punjab driving licence guide. The production service uses React, Vite, FastAPI, SQLite and a pinned offline GTE worker. Visitors can use the chat as guests. Signed-in users can revisit their own conversations.

The Fiery Nova theme uses CSS light, embers and a procedural orb. Mobile layouts cap the visible particle count at 12. Reduced-motion mode renders the static design.

## Run on Windows

Place the untouched organizer CSVs in the repository root as `license_kb.csv`, `license_kb_v2.csv` and `test_queries.csv`. The practice CSV is used for evaluation. Organizer CSVs and local secrets are excluded from Git.

~~~powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
py -3.14 -m venv .venv-gte
.\.venv-gte\Scripts\python.exe -m pip install -r requirements-embeddings.txt --extra-index-url https://download.pytorch.org/whl/cpu
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m scripts.activate_v2
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start-api.ps1
~~~

Use the supplied environments on the competition laptop. The GTE cache must contain revision `a9af15a6372d7d6b25e9fb07c2ccb9e1fe645644`. The local app is [available on port 8501](http://127.0.0.1:8501). For a browser-only development build, `npm.cmd --prefix frontend run dev` proxies the API to the local service.

## Administrator and dataset updates

Provision the administrator through `python -m scripts.new_admin` and restart FastAPI. The default administrator email is `admin@griphens.local`. The operator can set `GRIPHENS_ADMIN_EMAIL` in the ignored `.env` before starting. The competition machine’s generated password remains in the existing DPAPI-protected file.

~~~powershell
$protected = Get-Content -LiteralPath '.runtime\operator-admin.dpapi' | ConvertTo-SecureString
(New-Object System.Net.NetworkCredential('admin', $protected)).Password | Set-Clipboard
~~~

Sign in on localhost and open **Versions**. Preview an organizer CSV, confirm the checksum and change counts, then activate. The version history can restore v1. The local v2 activation script initializes the original snapshot if needed, verifies v2, then switches after indexing succeeds.

## Verification and public service

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.evaluate --dataset license_kb_v2.csv
.\.venv\Scripts\python.exe -m scripts.evaluate --dataset license_kb_v2.csv --queries tests/unseen.csv --suite unseen
npm.cmd --prefix frontend test
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start.ps1 -Public -Provider Ngrok
node scripts/smoke-browser.mjs https://prankster-encounter-docile.ngrok-free.dev
~~~

FastAPI serves the compiled React bundle and API on one origin. Existing ngrok forwarding targets port 8501. Leave the laptop and tunnel running through judging. The pre-migration recovery tag is `streamlit-recovery-20261211`.

To exercise signup without writing production accounts, build the preview with the command below and start it on loopback. It uses a separate SQLite database and copies the existing vector cache.

~~~powershell
npm.cmd --prefix frontend run build -- --outDir dist-nova
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start-api.ps1 -Port 8502 -Isolated
$env:GRIPHENS_VERIFY_USER = '1'
node scripts/smoke-browser.mjs http://127.0.0.1:8502
Remove-Item Env:GRIPHENS_VERIFY_USER
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/stop.ps1 -StageOnly
~~~

The previous verified React and FastAPI release is tagged `fiery-nova-recovery-acb8564`.

Read [Architecture](ARCHITECTURE.md), [Security](SECURITY.md), [Evaluation](EVALUATION.md), [Project state](PROJECT_STATE.md), and [Viva guide](VIVA_GUIDE.md).
