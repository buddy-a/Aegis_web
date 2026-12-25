# PROJECT AEGIS: Phases 1 to 11

Zero-budget build for a phone-first workflow.

## Phase 1: Foundation
- **Backend (FastAPI):** health, register, login (JWT), `/me`, audit log of auth events.
- **Mobile (Flutter):** dark shell with five bottom-nav modules.
- **CI (GitHub Actions):** backend tests, Flutter tests, release APK artifact.

## Phase 2: Migrations and demo data
- **Alembic:** `alembic upgrade head` builds the schema. Migrations `0001` (users, audit) and `0002` (intel events).
- **Demo data:** `python -m app.seed` adds 6 fictional rows. Each has `is_demo: true` and a `DEMO:` title. They are not real news.
- **Endpoints (login required):** `GET /api/intel/events` (filter and pagination) and `GET /api/command/summary`.

## Phase 3: Command Center (Home tab)
- **Login screen:** Base URL, username, password. The token stays in memory and is cleared on sign-out or app close.
- **Home tab:** reads the summary endpoint and shows:
  - total, demo and category counts,
  - the category breakdown,
  - the 5 latest events.
- **States:** loading spinner, error card with Retry, empty state with the seed command, and pull-to-refresh.
- **Demo label:** a chip shows how many events are sample rows.
- **Other tabs:** still placeholders. They come in later phases.

## Phase 4: Globe (map tab)
- **Endpoint (login required):** `GET /api/globe/events`. Returns only events with coordinates. Filter by `category`, `limit` up to 200.
- **Category chips:** All, Global, Cyber, Investigation, Environment.
- **Map:** OpenStreetMap tiles via `flutter_map`, no API key needed. Tap a pin to see its title.
- **List:** located events below the map, with coordinates and source.
- **States:** loading, error with Retry, empty state, and pull-to-refresh.
- **Tile use:** the public OSM tile server is fine for personal use. For heavy use or an app store release, switch to a tile provider with its own terms.

## Phase 5: Investigate (documents)
- **Upload (login required):** `POST /api/documents`, multipart field `file`. Accepts `.txt`, `.md`, `.csv`, `.log`. UTF-8 text only, max 1 MB, not empty, no binary content. Path parts in the filename are stripped.
- **List and read:** `GET /api/documents` and `GET /api/documents/{id}`.
- **Extraction (heuristic):**
  - emails, URLs and IPv4 addresses (unique, sorted),
  - ISO dates `YYYY-MM-DD`, skipping invalid ones like `2026-02-30`, shown as a timeline with the line each date came from.
- **Every response carries a disclaimer.** Extraction is pattern matching. It finds candidates, it does not verify facts.
- **Audit:** each upload is written to the audit log.
- **Mobile:** Investigate tab with an upload button (file picker), the document list, and a detail screen with entities, timeline and a text preview.
- **Not yet:** PDF and DOCX parsing, names and organisations (needs NLP), relationship graph, and summaries from an LLM.

## Phase 6: Cyber Defense (defensive only)
- **Scope:** this module reads login logs you are authorised to hold. It finds patterns and recommends defensive steps. It does not scan, probe, attack, or touch any system.
- **Import (login required):** `POST /api/cyber/logs` with a JSON body `{"entries": [...]}`. Each entry has `timestamp`, `username`, `ip_address`, `outcome` (`success` or `failure`), and optional `source`. Max 1000 entries per batch.
- **Alerts (login required):** `GET /api/cyber/alerts` runs the rules over all stored logs and returns alerts, counts by severity, and a disclaimer.
- **Rules (thresholds in `app/cyber_rules.py`):**
  - repeated failed logins per account, or per IP (5 or more in 10 minutes). High at 10 or more.
  - a success right after 5 or more failures for the same account (high).
  - successful logins between 00:00 and 05:00 UTC (low).
  - successful logins from 3 or more IPs within an hour (medium).
- **Every alert has a recommended action.** Alerts are leads for a person to check, not proof of an attack.
- **Demo:** `python -m app.seed` adds 9 fictional logs (RFC 5737 documentation IPs, account `demo_user`) that trigger each rule once.
- **Mobile:** Cyber tab with an import button (JSON file), severity counts, the alert list, and a detail sheet with the recommended action.
- **Not yet:** other event types (firewall, web server), alert status tracking, and notifications.

## Phase 7: Secure Vault
- **Encryption:** every file is encrypted with Fernet (AES with HMAC) before it is stored. The key comes from `VAULT_KEY` and is never saved in the database.
- **Set the key first:** `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`, then put it in `.env` as `VAULT_KEY`. **If you lose it, the stored files cannot be recovered.** Keep a copy somewhere safe.
- **Without a key:** the vault returns 503 and stores nothing. Plaintext is never written.
- **Limits:** 5 MB per file, categories `evidence`, `reports`, `contacts`, `other`.
- **Endpoints (login required):**
  - `POST /api/vault/files` (multipart: `file`, optional `category`)
  - `GET /api/vault/files` (your files and files shared with you, optional `category`)
  - `GET /api/vault/files/{id}` and `GET /api/vault/files/{id}/download`
  - `POST /api/vault/files/{id}/grants` with `{"username": ...}`, owner only
  - `DELETE /api/vault/files/{id}/grants/{username}`, owner only
  - `DELETE /api/vault/files/{id}`, owner only
  - `GET /api/vault/files/{id}/audit`, owner only
- **Access rules:** owner has full control. A user with a grant can read. Anyone else gets 404, so the file's existence is not revealed.
- **Audit:** upload, read, grant, revoke, delete, and every denied attempt are recorded per file. Deletions keep their audit trail on purpose.
- **Mobile:** Vault tab with category filter, store button, file details, sharing info, audit trail (owner), and delete (owner).
- **Not yet:** saving downloads to the phone, client-side encryption, key rotation, and MFA for vault access.

## Phase 8: Intelligence Graph
- **Endpoint (login required):** `GET /api/graph` returns `nodes`, `edges`, `counts` by type, and a disclaimer.
- **Node types:** `document`, `entity` (email, URL or IP found in a document), `event`, `organisation` (the source that reported an event), `location` (event coordinates, rounded to 0.1 degree).
- **Relations:**
  - `mentions`: document to entity.
  - `shares_entity`: two documents that mention the same entity. Limited to 20 documents per entity to keep the graph readable.
  - `reported_by`: event to organisation.
  - `located_at`: event to location, only when coordinates exist.
- **Evidence rule:** every edge lists the document or event it came from, with the matched text. An edge without evidence is never created.
- **Computed on the fly:** nothing is stored twice. The graph uses the newest 200 documents and 200 events.
- **Mobile:** the hub icon on the Investigate tab opens the relationship explorer. Filter by node type, and expand any relationship to see its sources.
- **Not yet:** a drawn, zoomable graph canvas, saved graphs, and relationships from names or organisations found in text (needs NLP).

## Phase 9: Earth Observer
- **Real public data, no invented feed.** `POST /api/earth/sync` downloads the USGS earthquake feed (public, no API key). Only when you press **Sync feed**. If the feed cannot be reached, you get a 502, not sample data.
- **Stored rows** are `category: environment`, `source_name: USGS`, `is_demo: false`, with a link to the USGS event page. Duplicates are skipped by source URL.
- **Migration 0006** adds `magnitude` to intel events.
- **Endpoints (login required):**
  - `GET /api/earth/events?days=30&lat=&lon=&radius_km=200` lists events, optionally filtered by distance from a point.
  - `GET /api/earth/analysis?lat=&lon=&radius_km=&days=` returns the event count, largest magnitude, and nearest event.
- **Distance:** great-circle (haversine) distance in km.
- **Analysis is not a forecast.** It describes reported events only, with a disclaimer on every response.
- **Mobile:** tap **Earth Observer** at the top of the Globe tab. It has a sync button, 7/30 day filter, area analysis from typed coordinates, and the event list.
- **Not yet:** satellite imagery (needs a licensed provider), environmental change maps over time, the drawn map layer for events, GDACS or other disaster feeds, and location from the phone's GPS.
- **Sandbox note:** the USGS download was NOT run from the build sandbox. Tests use a fixed sample shaped like the real feed. The first real sync happens when you press the button.

## Phase 10: Predictive Analytics
- **Endpoint (login required):** `GET /api/analytics/report?category=environment&weeks=12` (categories: global, cyber, investigation, environment; weeks 4 to 52).
- **Three separate parts in every response:**
  1. **Observed** (facts): weekly counts from stored records, UTC weeks starting Monday, zero weeks included.
  2. **Predictions** (not facts): linear trend, a 4-week forecast with a 95% band, each item marked `is_prediction: true`.
  3. **Scenarios** (assumptions): continue trend, damped trend (half the slope), and flat. Labelled as what-ifs.
- **Confidence:** LOW under 8 weeks of data. Otherwise based on how well the linear trend fits (R²). The reason is always stated.
- **Risk indicators:** only one for now. The latest week against the average of earlier weeks, marked elevated at 1.5x or more. It is an indicator, not a risk assessment.
- **Demo rows are counted and disclosed** in `demo_events_included`, never hidden.
- **Method limits:** ordinary least squares, no seasonality, no outside factors. It is a baseline for comparison only.
- **Mobile:** **Predictive analytics** button on the Home tab. Observed facts come first, and the prediction section is labelled "not facts".
- **Not yet:** seasonal models, validation against held-out weeks, and risk models with real inputs.

## Phase 11: Security hardening (MFA, roles, closed registration)
- **Registration is closed** after the first account. That account is admin. Everyone else is created by an admin via `POST /api/admin/users`. This closes the gap where anyone reaching the server first could become admin.
- **Roles:** `admin`, `analyst`, `viewer`. The `require_roles()` dependency checks them. Admin endpoints use it.
- **Admin endpoints (admin only):**
  - `GET /api/admin/users`
  - `POST /api/admin/users` with `username`, `password` (12+ characters), `role`
  - `PATCH /api/admin/users/{username}` with `role` and/or `is_active`
  - The last active admin cannot be demoted or deactivated (409).
- **MFA (TOTP, RFC 6238, standard library only):**
  - `POST /api/auth/mfa/setup` returns a secret and an `otpauth://` URI. MFA stays off.
  - `POST /api/auth/mfa/enable` with `{"code": "123456"}` turns it on after a valid code.
  - With MFA on, login without a code returns 401 `mfa_required`. A wrong code returns 401 `invalid mfa code`. Both are audited.
  - Codes accept one 30-second step either side, for clock drift.
- **Mobile:** the shield icon in the app bar opens **Security** (setup and turn on). The login screen asks for the code when the server says `mfa_required`.
- **Migration 0007** adds `mfa_secret` and `mfa_enabled` to users.
- **Viewer role (Phase 12):** viewers can read everything but cannot upload documents, import cyber logs, store or share vault files, or sync the earth feed. Those return 403.
- **MFA recovery codes (Phase 12):** 8 single-use codes are shown once when MFA is enabled. Use one in place of the 6-digit code at login. Regenerate with `/api/auth/mfa/recovery/regenerate` (needs a current authenticator code). Codes are stored as SHA-256 hashes.
- **Admin screen (Phase 13):** admins see an Admin button in the app bar. It lists accounts, creates users (12+ character password), changes roles, and turns accounts on or off. The server enforces the same rules, including keeping at least one active admin.
- **Session revocation (Phase 14):** `POST /api/auth/sessions/revoke` signs you out everywhere and returns a fresh token for this device. Admins can do the same for anyone with `POST /api/admin/users/{username}/revoke-sessions`. Tokens carry a version number, so old tokens stop working right away.
- **Password reset (Phase 14):** an admin issues a one-time code with `POST /api/admin/users/{username}/reset-code`. It lasts 15 minutes. The user sets a new password at `POST /api/auth/password/reset`, which also signs out every old session. No email is used, so the admin passes the code over privately.
- **In the app (Phase 14):** Security screen has "Sign out everywhere else". Admin screen has a menu per user for "Issue reset code" and "Sign out everywhere". The reset form for users is not in the app yet. Use the API for now.
- **Docker (Phase 14):** `backend/Dockerfile` and `docker-compose.yml` run the API with PostgreSQL. See the comments at the top of the compose file for the two secrets to set.
- **API docs (Phase 14):** `docs/API.md` is generated from the code by `backend/scripts/gen_api_docs.py`. The live version is at `/docs` on a running server.
- **Known limits:** the reset endpoint has no attempt limit yet. Codes are 8 hex characters and expire in 15 minutes. Tokens issued before Phase 14 need one fresh sign-in.
- **Not yet:** an AI assistant (needs a paid or reliable free API, not in scope for now).

## Run the backend
```
cd backend
cp .env.example .env           # set JWT_SECRET to a long random string
pip install -r requirements.txt
alembic upgrade head
python -m app.seed
pytest -q
uvicorn app.main:app --reload
```
On the login screen, keep Base URL as `http://127.0.0.1:8000` when the backend runs on the same device. For a hosted API, paste its URL there.

## Get the APK without a laptop
1. Create a GitHub repo and upload this folder.
2. Open **Actions**, choose **Build and test**, then **Run workflow**. It also runs on every push.
3. Download the `aegis-apk` artifact.

## Honest status
- **Backend:** tested in the build sandbox (158 tests, migrations 0001 to 0011 included).
- **Flutter (Phases 3 to 11):** written but NOT compiled or tested. Flutter is not installed in the sandbox. Expect a few compile errors on the first build. Send the full list and they will be fixed together.
- **Not yet:** live news, AI summaries, and Docker.

## Phase 15: Themes and branding

- **Light or dark:** the toggle in the app bar switches the theme. Your choice is saved on the phone. The login screen uses dark until you sign in.
- **Brand footer:** "BUDDY😈" shows at the bottom of the app.
- **Storage:** the theme choice uses `shared_preferences`. If storage fails, the app still works and uses dark for that session.

## Phase 16: Hardening and the reset form

- **Sign-in lock:** 5 wrong passwords or MFA codes within 15 minutes lock that username for 15 minutes (HTTP 429). A correct sign-in clears the count. Trade-off: someone guessing a username can lock that user out briefly.
- **Reset attempt limit:** 5 wrong reset codes lock resets for that user and burn the active code. An admin must issue a new one. Issuing a new code also clears the lock.
- **Reset form in the app:** "Forgot password?" on the login screen opens a form for username, code, and new password. No sign-in is needed.
- **Security headers:** every response has `nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: no-referrer`. API responses are `Cache-Control: no-store`.
- **CORS:** browsers are blocked by default. Only origins listed in `CORS_ORIGINS` (comma-separated) may call the API. `*` is not allowed. The phone app does not need CORS.
- **Production checks:** `python -m app.prodcheck` lists problems such as a weak JWT secret, missing VAULT_KEY, SQLite in production, or a wildcard CORS. Set `AEGIS_ENV=production` on the server and the API refuses to start while problems remain.
- **Known limits:** the lock is per username, not per IP. Rate limits are stored in the database, so they hold across restarts.

## Phase 17: Live headlines, alerts, exports, backups

- **Headlines:** analysts and admins press "Fetch latest headlines" to pull public RSS feeds (CISA advisories, BBC Technology, Krebs on Security). No API keys. A feed that fails is reported, and the others still load. Feed URLs are in `backend/app/news.py`. If one moves, change its URL there.
- **Alerts in the app:** the app checks every minute for new high-severity cyber alerts, M6+ earthquakes, and new headlines. The bell shows the count. Nothing is pushed to the phone, so you see updates only while the app is open.
- **CSV exports:** documents, cyber alerts, and (admin only) the audit log. Output is copied from the app. Cells starting with `=`, `+`, `-`, or `@` are prefixed with an apostrophe so spreadsheets do not run them as formulas. Vault files are never exported.
- **Backups:** `python scripts/backup_db.py` in `backend/` copies SQLite and checks every table's row count against the copy. PostgreSQL uses `pg_dump`, which must be installed. Test a restore on a copy before you need it. Backups go to `backend/backups/`, which is git-ignored.
- **Dependency added:** `defusedxml`, to read RSS safely.

## Phase 18: Hardening the app and the server

**Language:** the whole app is in English. No Kiswahili strings in the code.

**What protects the phone app**
- **Obfuscated release build:** CI builds with `--obfuscate --split-debug-info`. Class and method names are scrambled, which makes the APK harder to read. The symbol files stay in the build folder and are not published.
- **Auto-lock:** signs out after 10 minutes without a touch, or after 5 minutes in the background. The token is held in memory only, so it is gone once the app closes.
- **Nothing stored on the phone** except the light or dark choice. No tokens, no data, no logs.
- **No debug output** in the app code.

**What protects the server**
- **API docs are off in production** (`/docs`, `/redoc`, `/openapi.json`). Set `AEGIS_ENV=production`.
- **Generic errors:** a crash returns `{"detail": "internal error"}`. Details go to the server log only.
- **No server version header**, and the API runs as a non-root user in Docker.
- The sign-in lock, reset limits, RBAC, encrypted Vault, and audit trail from earlier phases still apply.

**What this cannot stop**
A phone is in the hands of the person who holds it. Someone who gets the APK can still read the app's screens and watch the traffic it sends. Obfuscation makes that slower, not impossible. Root and debugger detection need third-party packages that are not part of this build, and they can be bypassed too. Real protection lives on the server: the data, the keys, and the rules. The app holds none of the secrets. Keep `JWT_SECRET`, `VAULT_KEY`, and the database password out of the app and the repo.

## Phase 19: Polish

- **Home dashboard:** the top of Home shows the last 24 hours (high alerts, M6+ quakes, new headlines), then the event overview.
- **Loading:** pages show pulsing placeholder blocks instead of a bare spinner.
- **Empty states:** screens with no data explain what is missing and what to do next.
- **Large fonts:** text scales with the system setting, up to 2x. Layouts are built to wrap, not overflow.
- **Tablets:** content stays in a column up to 720 px wide.
- **Labels:** the bottom navigation shows real descriptions for each module.
- **Compile review:** a static read of every Dart file found and fixed one test that did not match the shell's constructor, and two pull-to-refresh paths without error handling. Still not compiled on a real SDK. GitHub Actions is the first real check.

## Phase 20: Web version

The same features run in a browser, with no APK build needed.

- **Where:** the server serves the page at `/web/`. Open `https://<your-server>/web/` on a phone or laptop. The root `/` redirects there.
- **Local test:** from `backend/`, run `uvicorn app.main:app --reload`, then open `http://127.0.0.1:8000/web/`.
- **What it does:** sign-in (with MFA and reset codes), Command Center, alerts and headlines, documents (upload and entity review), the vault (store, download, share, delete), account sessions, and admin user management.
- **Security:** the page uses a strict Content-Security-Policy, so it runs no inline or outside scripts. The sign-in token is kept in `sessionStorage`, which clears when the tab closes. Nothing is stored in the browser otherwise, except the light or dark choice.
- **Not yet in the web version:** two-factor setup (use the phone app or the API for now).
- **No build step:** the files are plain HTML, CSS, and JavaScript in `backend/app/web/`.

## Deploy (free)

1. **Database:** create a free project at neon.tech and copy the connection string. It starts with `postgresql://`.
2. **Key:** make a Fernet key with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. This is `VAULT_KEY`.
3. **Server:** on render.com choose **New → Blueprint** and select this repo. Render reads `render.yaml`, builds `backend/Dockerfile`, and asks for `DATABASE_URL` and `VAULT_KEY`. `JWT_SECRET` is generated for you.
4. **Open:** `https://<your-service>.onrender.com/web/` on your phone.
5. **First account:** the first `POST /api/auth/register` becomes admin. `AEGIS_ENV` is left unset during the first test so `/docs` is available to make that call. After that, set `AEGIS_ENV=production` in Render to hide the docs.
