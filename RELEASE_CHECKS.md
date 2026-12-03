# Release checks and error handling

## Security and resilience changes

| Situation | Behavior | Implementation |
|---|---|---|
| Expired, invalid, or revoked access token | Return 401. The UI clears the session and offers sign-in again. Sign-out revokes that token while other sessions stay signed in. | `backend/app/auth/security.py`, `auth/permissions.py`, `routes/auth.py`, `frontend/src/App.jsx` |
| Too many login, registration, or Groq requests | Count attempts in PostgreSQL so API workers use the same counters. Return 429 with a retry delay. Rate buckets and expired sessions are cleaned up during subsequent traffic. | `backend/app/auth/rate_limit.py`, `backend/scripts/sql/005_session_security.sql` |
| Oversized or malformed API request | Cap write requests at 256 KiB even when streamed. Return 413 for excessive input and validation errors without echoing submitted values. | `backend/app/http.py` |
| Database trouble | Return a safe error and request ID. Temporary connection and pool failures return 503. SQLAlchemy hides query parameters in logs. | `backend/app/http.py`, `app/database.py` |
| Hosted browser access | Allow only configured origins. Require TLS for remote PostgreSQL production URLs. The frontend checks its API URL during Vercel builds, and the hosted site uses browser security headers. | `backend/app/config.py`, `app/main.py`, `frontend/vite.config.js`, `frontend/vercel.json` |
| Stale evidence or conflicting assignment | Lock the relevant record, prevent conflicting reassignment, and reject approval of a draft based on older evidence. Preserve original reports and saved decisions. | `backend/app/services/intelligence.py`, `services/reviews.py`, `services/leader.py` |
| Groq timeout, rate limit, invalid output, or fabricated IDs | Return a retryable error or an empty selection where appropriate. Keep cloud comparisons separate from database writes. Release database connections during the external call. | `backend/app/rag/llm.py`, `rag/assistant.py`, `rag/linking.py` |
| Gemini timeout, invalid vector, or edited incident text | Keep the committed incident and its source reports available. Invalidate vectors on text edits. Retry indexing with the backfill command. | `backend/app/rag/embeddings.py`, `backend/scripts/sql/006_incident_embeddings.sql` |
| Browser network failure | Show a readable error for invalid responses, unreachable services, timeouts, and rate limits. Saves are explicit, so the user can check the record before retrying. | `frontend/src/services/api.js` and role pages |
| Missing map data or tile outage | Keep all incidents in the table. Count unmapped records and retain overlays when the map background fails. | `backend/app/services/geo.py`, `frontend/src/components/IncidentMap.jsx` |
| Partial startup | `/healthz` responds when the process is live. `/readyz` checks the signing-secret configuration, latest applied migration, and classifier artifact. | `backend/app/routes/health.py`, `render.yaml` |

JWTs issued before migration 005 require a fresh sign-in. A successful logout revokes the server session. If the browser loses its connection during logout, it clears its local session and reports that the server could not confirm revocation. A browser reload also requires sign-in.

## What the test suite covers

- Reporter registration, login, role guards, report ownership, preserved witness text, revocation, invalid requests, and shared rate limits.
- All migrations from an empty schema, migration reruns, upgrades that preserve earlier data and decisions, and a repeatable fictional-data seed.
- Investigator queue, report grouping, existing-case assignments, duplicate-assignment prevention, and PostgreSQL full-text retrieval.
- Trained classifier probabilities and urgency differentiation, analyst approval and rejection, stale evidence, validated Groq suggestions, and confirmed historical corroboration.
- Leader filters, ordering, villain counts and dossiers, zone colors, unknown locations, explicit linking dispositions, and reassessment.
- Production configuration, CORS preflight, HTTP security headers, readiness, the Vite deployment build, and a responsive browser workflow across roles.

See [team verification commands](TEAM_SETUP.md#2-verify-the-complete-zip-locally). The [GitHub Actions workflow](.github/workflows/ci.yml) runs the checks against a PostgreSQL 17 service and Chromium when the team publishes the integrated branch. Cloud credentials and customer data are unnecessary for these checks.

## Verification boundary

Local verification uses disposable databases and a real browser. Gemini responses, Groq responses, and map tiles are controlled in browser tests. The vector-enabled suite runs PostgreSQL cosine queries on controlled vectors, and the classifier runs the trained model. Complete the [hosted smoke test](DEPLOYMENT.md#5-run-the-hosted-smoke-test-on-multiple-devices) after setting up your Neon database, Render service, and Vercel project. Record those results separately from the local tests.
