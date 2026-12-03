# Hosted release with Neon, Render, and Vercel

Deploy the merged `main` commit after [the team verification](TEAM_SETUP.md#9-integrator-merges-verifies-and-hands-off) passes. Use a staging database for the first deployment and hosted smoke test. Each hosted role uses the same public Vercel URL. Render hosts the API, and Neon holds the shared records.

## 1. Create Neon PostgreSQL

1. Create a Neon project and choose the region used by your Render API, or the closest available region.
2. Create a dedicated database and owner role for this application. Copy the **direct connection URL** from Neon's Connect dialog with pooling turned off. Preserve its SSL query parameters. Retain this URL for migrations and one-time provisioning. [Neon connection reference](https://neon.com/docs/get-started/connect-neon)
3. Keep the URL in Render's environment settings and local session-only variables when provisioning. Never put it in a Vercel `VITE_*` field, Git command, commit, screenshot, or shared ZIP.
4. Enable pgvector in the application database using the owner role before the first deploy if the runtime role lacks extension privileges. Run `CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;` in the Neon SQL editor. [Neon pgvector](https://neon.com/docs/extensions/pgvector)

## 2. Create the Render API

Import the repository as a Render Blueprint using the root `render.yaml`, or create a Python Web Service with these equivalent settings. Render needs the repo root so the classifier can see `data/`. [Render FastAPI deployment](https://render.com/docs/deploy-fastapi)

| Setting | Value |
|---|---|
| Repository branch | `main` |
| Root directory | Repository root |
| Python environment | `PYTHON_VERSION=3.14.7` |
| Build command | `cd backend && python -m pip install -r requirements.txt && python -m app.ml.train --metrics /tmp/flame-threat-metrics.json` |
| Start command | `cd backend && python -m scripts.init_db && exec python -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT"` |
| Health check | `/readyz` |
| `DATABASE_URL` | Neon direct URL, including SSL query settings |
| `JWT_SECRET` | Render-generated strong secret, or a freshly generated secret of at least 32 bytes |
| `APP_ENV` | `production` |
| `FRONTEND_ORIGINS` | Exact production Vercel URL, such as `https://your-project.vercel.app` |
| `GROQ_API_KEY` | Backend-only key for investigator and analyst suggestions |
| `GROQ_MODEL` | `openai/gpt-oss-20b` |
| `GEMINI_API_KEY` | Backend-only key for analyst query embeddings and incident indexing |
| `GEMINI_EMBEDDING_MODEL` | Optional. Defaults to `gemini-embedding-2` |

Use the final Vercel origin once it is known. If the first Render deploy precedes Vercel, leave the origin list empty and fill it before the hosted sign-in test. The API rejects cross-origin browser calls until a matching origin is configured. Comma-separate additional trusted staging origins. Leave paths and wildcards out of the list. Register production and staging deployments separately when they contain different data.

After deploy, confirm the API endpoints return the expected JSON.

```powershell
$Api = 'https://YOUR-SERVICE.onrender.com'
Invoke-RestMethod "$Api/healthz"
Invoke-RestMethod "$Api/readyz"
```

Expect `ok` for liveness and `ready` after the latest migration, the model artifact, and JWT configuration are present. The startup migration command is numbered, transactional, and safe to rerun. For a service plan with a pre-deploy command, you can move `cd backend && python -m scripts.init_db` into that step and keep only Uvicorn in the start command. [Render deploy steps](https://render.com/docs/deploys)

### Separate the runtime and migration credentials when possible

For a long-lived deployment, use a dedicated Neon application runtime role with data permissions and keep the direct owning role for migrations. After the owner creates the schema, have that owner grant the runtime role usage on `public`, table read/write permissions, and sequence access. Set the default grants as the role that creates the tables so later migrations inherit them.

```sql
GRANT CONNECT ON DATABASE flame_threat TO flame_runtime;
GRANT USAGE ON SCHEMA public TO flame_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO flame_runtime;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO flame_runtime;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO flame_runtime;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO flame_runtime;
```

Substitute your actual database and role names. Set `DATABASE_URL` to the runtime role's URL and `MIGRATION_DATABASE_URL` to the migration role's direct URL. The start command can still run both pieces. For stronger isolation, run migrations externally or in a separately permissioned release job and keep the migration URL off the running web service. Back up or branch the database before applying future schema changes to live records.

## 3. Provision the first administrator

After the first successful Render migration, run these commands locally from `backend/` with the project's virtual environment. The following Windows prompt stores the connection URL in the current terminal process. Use the direct URL for a role with the required data permissions.

```powershell
$env:DATABASE_URL = (Get-Credential -UserName 'neon-url' -Message 'Paste the Neon URL in the password field').GetNetworkCredential().Password
try {
    .\.venv\Scripts\python.exe -m scripts.create_admin release_admin
} finally {
    Remove-Item Env:DATABASE_URL
}
```

Use the application's prompt to choose the administrator password. In staging or a fictional demonstration database, you can also run `python -m scripts.seed_db` in the same block before clearing the URL. That loads labelled fictional incidents and confirmed example links. Keep demo fixtures in a database intended for them.

After deploying the vector migration and adding or importing archive incidents, backfill their vectors from a terminal with the backend dependencies installed. This command needs the database URL and Gemini key in the running process. Use the runtime role with the grants above or the owning role.

```powershell
$env:DATABASE_URL = (Get-Credential -UserName 'neon-url' -Message 'Paste the Neon URL in the password field').GetNetworkCredential().Password
$env:GEMINI_API_KEY = (Get-Credential -UserName 'gemini' -Message 'Paste the Gemini key in the password field').GetNetworkCredential().Password
try {
    .\.venv\Scripts\python.exe -m scripts.backfill_embeddings
} finally {
    Remove-Item Env:DATABASE_URL, Env:GEMINI_API_KEY
}
```

## 4. Create the Vercel website

1. Import the same repository, choose the `main` branch for production, set **Root Directory** to `frontend`, and use the Vite preset with Node.js 24 as the tested major version.
2. In Vercel's Production environment, set `VITE_API_URL` to the absolute HTTPS Render origin, for example `https://your-service.onrender.com`. Use the origin alone, with no `/api` suffix. This public value is read at build time. Redeploy after changing it. [Vercel Vite deployment](https://vercel.com/docs/frameworks/frontend/vite)
3. Keep `frontend/vercel.json` in the Vercel root. It configures the SPA fallback and browser security headers. Its Content Security Policy permits calls to `*.onrender.com` and OpenStreetMap tiles. If you use a separate custom API domain, add its exact HTTPS origin to `connect-src` in that file and redeploy.
4. Copy the actual production Vercel origin into Render's `FRONTEND_ORIGINS` and apply the Render change. Browser origins must match the complete scheme and hostname. Use only the frontend URL to share the app with teammates.

The tile layer makes ordinary browser requests to OpenStreetMap and shows attribution on the map. Incident overlays and the incident table stay available if the tiles fail. [OpenStreetMap tile usage policy](https://operations.osmfoundation.org/policies/tiles/)

## 5. Run the hosted smoke test on multiple devices

1. Open the Vercel URL in a private window. Verify the login page loads. Sign in as the bootstrap admin and create separate investigator, analyst, and leader accounts. Send credentials through your team's approved private channel.
2. Register a reporter on another device. Submit an account with a recognizable fictional location such as Baxter Building. Verify it appears in the reporter's private report history.
3. Sign in as the investigator on a second device and create an incident from that report. Submit a second witness account, request similar incidents, and attach it to the same case. Compare the saved original text.
4. Sign in as the analyst. Generate and approve an ML assessment. After backfill, request related cases and villain suggestions so Gemini, pgvector, and Groq all participate. Confirm a supported link or record **Villain unknown**. Verify the case shows an approved level and current linking decision.
5. Sign in as the leader. Find the case by location or threat, check that it appears on the map when mappable, and inspect the linked profile when a confirmed link exists. Request reassessment and verify the analyst sees it in the queue.
6. Verify separate reporter accounts cannot view each other's reports. Sign out and verify the app returns to login. Confirm the two health endpoints and inspect the Render logs for errors.
7. Record the Git commit, URLs, test date, and result for each role. Ship after the hosted test passes. The automated project tests do not require or use cloud account credentials.

## Troubleshooting and rollback

| Symptom | Check |
|---|---|
| Vercel returns HTML for API calls | Set the absolute Render `VITE_API_URL` and redeploy Vercel. |
| Browser blocks the API request | Compare the exact Vercel origin with `FRONTEND_ORIGINS` and check the frontend CSP policy for the Render host. |
| Render readiness fails | Inspect migration logs, Neon SSL settings, the model-training step, and the JWT secret. |
| Groq returns rate limits or fails | Confirm the secret is in Render, check the provider account and model, and retry after the stated delay. Manual incident processing and local classification are available. |
| Analyst search has no indexed history | Check `GEMINI_API_KEY`, confirm the database has pgvector, and run the incident embedding backfill with the same model configured in Render. |
| Map has no point for a case | Enter NYC coordinates, a known place, or the borough during investigator creation. Unknown places stay in the list. |
| A deploy regresses | Roll the website and API to the last healthy compatible commit. For schema-affecting failures, use the database backup or staging branch after reviewing compatibility and data impact. Avoid running an older migration checkout against a database with newer migration history. |
