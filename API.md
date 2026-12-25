# PROJECT AEGIS API 1.7.0

Generated from the code by `backend/scripts/gen_api_docs.py`. Do not edit by hand.
The live, interactive version is at `/docs` on a running server.

## Sign-in

Send `Authorization: Bearer <token>` on every call except register, login, and
password reset. Get a token from `POST /api/auth/login`.

## Roles

- `viewer`: read-only.
- `analyst`: viewer rights, plus uploads, log imports, vault writes, and the earth sync.
- `admin`: everything, plus user management and session control.

## Endpoints

| Method | Path | Summary | Body fields |
|---|---|---|---|
| GET | `/api/admin/users` | List Users | - |
| POST | `/api/admin/users` | Create User | username, password, role |
| PATCH | `/api/admin/users/{username}` | Update User | role, is_active |
| POST | `/api/admin/users/{username}/reset-code` | Issue Reset Code | - |
| POST | `/api/admin/users/{username}/revoke-sessions` | Revoke User Sessions | - |
| GET | `/api/analytics/report` | Report | - |
| POST | `/api/auth/login` | Login | username, password, mfa_code |
| GET | `/api/auth/me` | Me | - |
| POST | `/api/auth/mfa/enable` | Mfa Enable | code |
| POST | `/api/auth/mfa/recovery/regenerate` | Regenerate Recovery | code |
| POST | `/api/auth/mfa/setup` | Mfa Setup | - |
| POST | `/api/auth/password/reset` | Reset Password | username, code, new_password |
| POST | `/api/auth/register` | Register | username, password |
| POST | `/api/auth/sessions/revoke` | Revoke My Sessions | - |
| GET | `/api/command/summary` | Command Summary | - |
| GET | `/api/cyber/alerts` | List Alerts | - |
| POST | `/api/cyber/logs` | Ingest Logs | entries |
| GET | `/api/documents` | List Documents | - |
| POST | `/api/documents` | Upload Document | file |
| GET | `/api/documents/{document_id}` | Get Document | - |
| GET | `/api/earth/analysis` | Analyse Area | - |
| GET | `/api/earth/events` | List Events | - |
| POST | `/api/earth/sync` | Sync Public Feed | - |
| GET | `/api/exports/alerts.csv` | Export Alerts | - |
| GET | `/api/exports/audit.csv` | Export Audit | - |
| GET | `/api/exports/documents.csv` | Export Documents | - |
| GET | `/api/globe/events` | Globe Events | - |
| GET | `/api/graph` | Get Graph | - |
| GET | `/api/health` | Health | - |
| GET | `/api/intel/events` | List Events | - |
| GET | `/api/news` | List News | - |
| POST | `/api/news/sync` | Sync | - |
| GET | `/api/notifications` | Summary | - |
| POST | `/api/vault/files` | Upload File | file, category |
| GET | `/api/vault/files` | List Files | - |
| GET | `/api/vault/files/{file_id}` | Get File | - |
| DELETE | `/api/vault/files/{file_id}` | Delete File | - |
| GET | `/api/vault/files/{file_id}/audit` | File Audit | - |
| GET | `/api/vault/files/{file_id}/download` | Download File | - |
| POST | `/api/vault/files/{file_id}/grants` | Grant Access | username |
| DELETE | `/api/vault/files/{file_id}/grants/{username}` | Revoke Access | - |
