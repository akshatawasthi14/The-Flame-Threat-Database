# The Flame Threat Database

A role-based threat-intelligence platform for the Fantastic Four: eyewitness accounts are preserved, grouped into incidents, classified by a local ML model, linked to villain dossiers with AI-assisted suggestions, and reviewed by analysts before anything becomes fact.

**DEV OR DIE · Web Development Track · Culrav-Avishkar, MNNIT Allahabad · Problem Statement 02 — Villain Intelligence & Threat Analysis**

One React application, one FastAPI backend and one PostgreSQL database serve five roles: reporter, investigator, analyst, leader and administrator. The RAG pipeline uses Gemini to create incident embeddings, PostgreSQL with pgvector to store and retrieve semantic vectors, and Groq for LLM-based ranking and structured reasoning.

## Contents

- [1. Overview](#1-overview)
- [2. Roles and workspaces](#2-roles-and-workspaces)
- [3. System architecture](#3-system-architecture)
- [4. Tech stack](#4-tech-stack)
- [5. Project structure](#5-project-structure)
- [6. Database design](#6-database-design)
- [7. Authentication, sessions and rate limiting](#7-authentication-sessions-and-rate-limiting)
- [8. Review workflow and evidence revisions](#8-review-workflow-and-evidence-revisions)
- [9. Incident matching and villain linking](#9-incident-matching-and-villain-linking)
- [10. Machine learning](#10-machine-learning)
- [11. Leader dashboard and heat map](#11-leader-dashboard-and-heat-map)
- [12. Synthetic dataset](#12-synthetic-dataset)
- [13. Evaluation](#13-evaluation)
- [14. API reference](#14-api-reference)
- [15. Complete local setup](#15-complete-local-setup)
- [16. Deployment](#16-deployment)
- [17. Testing and CI](#17-testing-and-ci)
- [18. Security and resilience](#18-security-and-resilience)
- [19. Known limitations](#19-known-limitations)
- [20. Further documentation](#20-further-documentation)
- [21. Acknowledgements](#21-acknowledgements)

---

## 1. Overview

The workflow is **Report → Group → Classify → Link → Review → Monitor**. Each stage is a concrete component:

| Stage | Who | Component |
|---|---|---|
| Report | Reporter | Submits an original eyewitness account with an optional location and observation time. The text is never rewritten; it stays attached to its report forever. |
| Group | Investigator | Reviews the unassigned queue, asks for ranked similar incidents, then attaches the report to an existing case or creates a new incident. |
| Classify | Analyst | A local Random Forest suggests Low / Medium / High / Critical with a probability for each class. The analyst chooses the final level and records a reason. |
| Link | Analyst | Groq ranks archived incidents and villain dossiers from a PostgreSQL shortlist. Suggestions are stored as `suggested`; the analyst confirms, rejects or records *Villain unknown* / *Unlinked*. |
| Review | Analyst | A case is **Analyst reviewed** only when both the threat decision and the linking decision are current for the latest evidence. |
| Monitor | Leader | Filters incidents, opens villain dossiers built from confirmed links, watches the NYC heat map, and can send a case back for reassessment. |

### Core design decisions

| Decision | Rationale |
|---|---|
| Original accounts are preserved separately from the incident summary | Grouping reports must never overwrite what a witness actually said. |
| AI output is stored as `suggested`, never `confirmed` | Similar wording is not evidence of responsibility. Only an analyst decision confirms a link or publishes a threat level. |
| The threat classifier runs locally; Groq is optional | Classification works with no API key. Without Groq the investigator can still group reports and the analyst can still classify and record a linking decision. |
| The model never sees the database; the server validates what it returns | Groq only ranks a shortlist of IDs supplied by the server. Returned IDs are checked against that shortlist and every displayed detail is loaded from PostgreSQL. |
| Evidence has a revision number | A decision made on older evidence cannot be confirmed. Attaching a new report advances the revision and returns the case to review, while the prior approved assessment and link history are retained. |
| Sessions are stored server-side | Logout revokes a token immediately, and other sessions stay signed in. |
| Rate limits live in PostgreSQL | Every API worker shares the same counters. |
| Reporter registration always creates a reporter | Staff accounts come only from an administrator or the provisioning scripts. |

---

## 2. Roles and workspaces

All roles use the same web app. After sign-in the interface opens the workspace for the account's role. An administrator can also switch into the Analyst and Leader views.

| Role | How the account is created | Workspace |
|---|---|---|
| Reporter | Self-registration (**Create a reporter account**) | Submit an account, list **My reports**, open one's own reports. Another reporter's report returns HTTP 404. |
| Investigator | Administrator screen or `scripts.create_investigator` | Unassigned report queue, **Generate Similar Incidents**, **Attach to existing incident**, **Create incident and attach report**. |
| Analyst | Administrator screen or `scripts.create_analyst` | **Awaiting review** queue, threat classification, villain link review, linking disposition. |
| Leader | Administrator screen or `scripts.create_leader` | Incident list with filters, villain leads, NYC heat map, reassessment requests. |
| Administrator | `scripts.create_admin` | Staff account management (investigator, analyst and leader accounts only). |

---

## 3. System architecture

```
 Browser (React 19 + Vite, Leaflet)
        │  JSON over HTTPS, Bearer token
        ▼
 FastAPI (Uvicorn) ── ApiProtection middleware: 256 KiB body cap, security headers,
        │               request IDs, safe database errors, CORS allow-list
        │
        ├── /auth  /reports  /investigator  /analyst  /leader  /admin  /healthz  /readyz
        │
        ├── services/   intelligence · reviews · leader · state · geo
        ├── rag/        lexical/context retrieval · Gemini embeddings · pgvector
        │               semantic retrieval · Groq structured ranking/reasoning
        ├── ml/         features · train · classifier (joblib artifact, loaded locally)
        └── auth/       Argon2id · JWT + server session · PostgreSQL rate limiting
                │
                ▼
        PostgreSQL + pgvector
          ├── application tables and full-text indexes
          └── incident_embeddings (768-dimensional Gemini vectors)

        migrations 001–006, applied in order by scripts/init_db
```

**Investigator matching path:** report → PostgreSQL shortlist (up to 24 incidents) → Groq ranks shortlist IDs → server drops any ID outside the shortlist → details loaded from PostgreSQL → ranked matches with reasons.

**Analyst linking path:** incident and witness excerpts → shortlist of historical incidents and villain dossiers → Groq ranks both → server validates IDs and counts corroboration only from *confirmed* links on distinct retrieved cases → suggestions stored as `suggested`.

**Local development:** Vite proxies `/api` to FastAPI on port 8000, so the browser makes same-origin calls. **Hosted:** Vercel serves the site, Render runs the API, Neon hosts PostgreSQL; `VITE_API_URL` and `FRONTEND_ORIGINS` connect the two.

---

## 4. Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite 7, Leaflet 1.9 (OpenStreetMap tiles), Playwright for browser tests |
| Backend | Python 3.14.7, FastAPI, Pydantic v2, Uvicorn |
| Database | PostgreSQL (CI uses 17), SQLAlchemy 2, psycopg 3, plain SQL migrations |
| Auth | Argon2id via argon2-cffi, PyJWT (HS256) with server-side sessions |
| Retrieval and ranking | PostgreSQL full-text/context retrieval for Investigator matching; Gemini-generated embeddings stored and searched with pgvector for semantic Analyst linking; LangChain Groq client with strict JSON Schema output |
| ML | scikit-learn (RandomForestClassifier, CalibratedClassifierCV), pandas, NumPy, joblib |
| Hosting | Vercel (frontend), Render free plan (API), Neon (PostgreSQL) |
| CI | GitHub Actions: PostgreSQL service, backend tests, Vite build, all-role Playwright test |

---

## 5. Project structure

```
flame-threat-database/
│
├── README.md
├── DEPLOYMENT.md                      # Neon, Render and Vercel steps
├── TEAM_SETUP.md                      # Team ownership and exact Git commands
├── RELEASE_CHECKS.md                  # Security, resilience and test coverage
├── render.yaml                        # Render blueprint for the API
├── .gitignore
├── .github/
│   └── workflows/
│       └── ci.yml                     # "Verify release" workflow
│
├── backend/
│   ├── requirements.txt               # Runtime packages
│   ├── requirements-dev.txt           # Runtime + test packages
│   ├── .env.example
│   │
│   ├── app/
│   │   ├── main.py                    # FastAPI app, CORS, middleware, routers
│   │   ├── http.py                    # Body cap, security headers, safe error handlers
│   │   ├── config.py                  # Database URL, JWT and CORS settings
│   │   ├── database.py                # Engine and session factory
│   │   ├── enums.py                   # Roles, statuses, threat levels, boroughs
│   │   │
│   │   ├── auth/
│   │   │   ├── security.py            # Argon2id hashing, JWT issue and decode
│   │   │   ├── permissions.py         # Current user, session check, role guards
│   │   │   └── rate_limit.py          # PostgreSQL request counters
│   │   │
│   │   ├── models/
│   │   │   ├── user.py
│   │   │   ├── session.py             # access_sessions, request_counters
│   │   │   ├── report.py
│   │   │   ├── incident.py
│   │   │   ├── villain.py
│   │   │   ├── link.py                # incident_villains
│   │   │   └── threat_assessment.py
│   │   │
│   │   ├── schemas/                   # Pydantic request and response models
│   │   │   ├── auth.py  report.py  incident.py  analyst.py  leader.py
│   │   │
│   │   ├── routes/
│   │   │   ├── health.py              # /healthz, /readyz
│   │   │   ├── auth.py                # register, login, logout, me
│   │   │   ├── reports.py             # Reporter endpoints
│   │   │   ├── investigator.py
│   │   │   ├── analyst.py
│   │   │   ├── leader.py
│   │   │   └── admin.py
│   │   │
│   │   ├── services/
│   │   │   ├── geo.py                 # NYC places, coordinates, heat-map grid zones
│   │   │   ├── state.py               # Reviewed-state rule
│   │   │   ├── intelligence.py        # Create incidents, attach reports
│   │   │   ├── reviews.py             # Assessments, link review, stale-evidence check
│   │   │   └── leader.py              # Filters, villain leads, reassessment
│   │   │
│   │   ├── rag/
│   │   │   ├── retriever.py           # PostgreSQL full-text/context + vector retrieval
│   │   │   ├── embeddings.py          # Gemini embedding client and incident vector indexing
│   │   │   ├── llm.py                 # Groq structured-output call
│   │   │   ├── assistant.py           # Investigator ranking and text redaction
│   │   │   └── linking.py             # Semantic related incidents and villain suggestions
│   │   │
│   │   └── ml/
│   │       ├── features.py            # Feature lists
│   │       ├── train.py               # Fit, calibrate, evaluate, save
│   │       ├── classifier.py          # Inference and review flag
│   │       └── trained_models/        # Generated joblib file (gitignored)
│   │
│   ├── scripts/
│   │   ├── init_db.py                 # Apply migrations in order (safe to rerun)
│   │   ├── seed_db.py                 # Load the fictional archive (safe to rerun)
│   │   ├── create_investigator.py     # Shared account helper
│   │   ├── create_admin.py  create_analyst.py  create_leader.py
│   │   └── sql/
│   │       ├── 001_reporter.sql
│   │       ├── 002_investigator.sql
│   │       ├── 003_analyst.sql
│   │       ├── 004_leader.sql
│   │       └── 005_session_security.sql
│   │
│   └── tests/
│       ├── browser_server.py          # Isolated API used by the browser test
│       ├── test_reporter.py  test_investigator.py  test_analyst.py  test_leader.py
│       ├── test_ml.py  test_groq_ranking.py  test_release.py
│
├── frontend/
│   ├── index.html
│   ├── package.json  package-lock.json
│   ├── vite.config.js                 # Dev proxy and Vercel build check
│   ├── vercel.json                    # Headers, SPA rewrite, build settings
│   ├── playwright.config.mjs
│   ├── .env.example                   # VITE_API_URL
│   ├── src/
│   │   ├── main.jsx
│   │   ├── App.jsx                    # Sign-in, registration, role workspace switch
│   │   ├── index.css
│   │   ├── pages/
│   │   │   ├── Reporter.jsx
│   │   │   ├── Investigator.jsx
│   │   │   ├── ReportWorkspace.jsx    # Report review and assignment
│   │   │   ├── Analyst.jsx            # Review queue
│   │   │   ├── AnalystCase.jsx        # Classification and link review
│   │   │   ├── Dashboard.jsx          # Leader incidents, villain leads, map
│   │   │   └── AdminPanel.jsx
│   │   ├── components/
│   │   │   └── IncidentMap.jsx        # Leaflet heat map
│   │   ├── services/
│   │   │   └── api.js                 # Fetch wrapper, session expiry, readable errors
│   │   └── utils/
│   │       ├── dates.js
│   │       └── useResource.js
│   └── tests/
│       ├── browser-flow.spec.mjs      # All-role browser test
│       └── start-stack.mjs            # Starts API and site for the test
│
└── data/
    ├── generate_dataset.py            # Seeded fictional data generator
    ├── villains.json                  # 24 villain profiles
    ├── incidents.json                 # 192 incidents
    ├── reports.json                   # 288 original reports
    ├── training_data.csv              # 2,400 development rows
    └── evaluation/
        ├── holdout_incidents.csv      # 480 held-out rows from separate groups
        └── threat_metrics.json        # Written by app.ml.train
```

The generated `.joblib` model, `.venv`, `node_modules`, `dist`, Python cache files and every `.env` are gitignored. The incident embedding table is created by migration `006_incident_embeddings.sql`; it stores vectors in PostgreSQL through the pgvector extension.

---

## 6. Database design

The schema is built by six numbered SQL migrations in `backend/scripts/sql/`. `scripts/init_db.py` applies them in order inside transactions and records each in `schema_migrations`. It is safe to rerun. Migration `006_incident_embeddings.sql` adds the incident-embedding storage required by semantic retrieval and uses PostgreSQL's pgvector extension.

| Migration | Adds |
|---|---|
| `001_reporter.sql` | `users`, `reports` |
| `002_investigator.sql` | `incidents`, `reports.incident_id`, full-text index on incidents |
| `003_analyst.sql` | Evidence revision and threat level on incidents, `villains`, `threat_assessments`, `incident_villains` |
| `004_leader.sql` | Linking status, reassessment fields, borough and coordinates on incidents |
| `005_session_security.sql` | `access_sessions`, `request_counters` |
| `006_incident_embeddings.sql` | `incident_embeddings` and the vector column/index used for semantic incident retrieval |

| Table | Key columns |
|---|---|
| `users` | `id`, `username` (unique, stored lower-case), `password_hash`, `role` |
| `reports` | `id`, `reporter_id` FK, `incident_id` FK (null until assigned), `account` (original text), `location`, `observed_at`, `submitted_at`, `status` (`submitted` / `assigned`) |
| `incidents` | `id`, `summary`, `description`, `location`, `observed_at`, `created_by`, `status` (`awaiting_analysis` / `needs_reassessment` / `reviewed`), `evidence_revision`, `reviewed_revision`, `evidence_updated_at`, `threat_level`, `linking_status` (`pending` / `linked` / `unknown` / `unlinked`), `link_reviewed_revision`, review reasons and reviewers, reassessment request fields, `borough`, `latitude`, `longitude` |
| `villains` | `id`, `name` (unique), `aliases`, `abilities`, `affiliations` (JSON lists), `characteristics`, `last_location`, `status` |
| `threat_assessments` | `id`, `incident_id` FK, `evidence_revision`, `suggested_level`, `confidence`, `probabilities`, `features`, `model_version`, `review_required`, `status` (`suggested` / `confirmed` / `rejected`), `final_level`, `reason`, reviewer and timestamps |
| `incident_villains` | `id`, `incident_id` FK, `villain_id` FK, `evidence_revision`, `status`, `source`, `reason`, `evidence_incident_ids`, `evidence_report_ids`, review fields; unique `(incident_id, villain_id)` |
| `access_sessions` | `id` (token `jti`), `user_id` FK (cascade delete), `expires_at` |
| `request_counters` | `bucket` (hashed scope and window), `hits`, `expires_at` |
| `incident_embeddings` | Incident reference, embedding model name, text version and 768-dimensional vector generated by Gemini; used for semantic similarity retrieval |
| `schema_migrations` | Names of applied migrations, used by `/readyz` |

**Constraints and indexes**

| Item | Purpose |
|---|---|
| `ck_incident_coordinates` | Latitude 40.45–40.95 and longitude −74.27 to −73.68 only, and both or neither |
| `uq_incident_villain` | One link row per incident and villain pair |
| GIN full-text index on `incidents` (`simple` config over description and summary) | Fast shortlist search |
| Partial index `ix_reports_unassigned` | Investigator queue |
| `ix_incidents_review_queue`, `ix_incidents_observed`, `ix_incidents_borough` | Analyst queue, leader sort and borough filter |
| `ix_incident_villains_villain` | Villain lead counts |
| Indexes on session and counter expiry | Cleanup of expired rows |

---

## 7. Authentication, sessions and rate limiting

| Aspect | Implementation |
|---|---|
| Passwords | Argon2id. 12–128 characters. Plaintext is never stored. An unknown username is verified against a dummy hash, so both failures return the same error. |
| Usernames | 3–64 ASCII letters, digits or underscores, lower-cased on save |
| Tokens | HS256 JWT with `sub`, `jti`, `iss`, `iat` and `exp`. Lifetime from `JWT_TTL_MINUTES` (default 60, allowed 1–1440). `JWT_SECRET` must be at least 32 bytes. |
| Sessions | Each login inserts an `access_sessions` row. Every request checks that the row exists and has not expired. Logout deletes it, so the token stops working at once. |
| Roles | `require_role(...)` guards each router. A wrong role gets HTTP 403. |
| Rate limiting | Counters in PostgreSQL: login 120 per 10 minutes per address and 12 per 10 minutes per account; registration 30 per 10 minutes per address; Groq requests are limited too. HTTP 429 with `Retry-After`. |
| Cleanup | Expired counters and sessions are removed during later traffic. |
| Transport | Remote PostgreSQL URLs require `sslmode=require` or stricter in production. Production CORS allows only exact HTTPS origins. |

Tokens issued before migration 005 require a fresh sign-in. A browser reload also requires sign-in.

---

## 8. Review workflow and evidence revisions

```
             analyst confirms            ┌───────────┐
 suggested ─────────────────────────────►│ confirmed │
     │                                   └───────────┘
     │ analyst rejects
     ▼
 ┌──────────┐
 │ rejected │
 └──────────┘
```

- Machine threat assessments and villain links are written as `suggested`. Only an analyst can move them to `confirmed` or `rejected`, with a reason.
- Every assessment and link records the **evidence revision** it was based on. When an investigator attaches a new report, the incident's revision advances. A draft built for older evidence can be dismissed or regenerated, and confirmation requires the current evidence.
- A case becomes **Analyst reviewed** when the threat decision and the linking decision are both current. A linking decision is either a confirmed villain link or an explicit disposition: `linked`, `unknown` or `unlinked`, each with a reason.
- A leader can send a case back with a reassessment reason, and an investigator can do the same by attaching a new report. The prior approved assessment and link history are kept, and a previously approved threat level still colours the map while the case waits.
- Original reports are never edited, and a report cannot be silently moved: a different existing assignment returns HTTP 409, while repeating the same assignment is safe.

---

## 9. Incident matching and villain linking

The project has **two related retrieval paths**. They do not both use embeddings, and Gemini does not replace Groq.

### Investigator: lexical and contextual matching

The Investigator report-matching path uses PostgreSQL full-text search and contextual filters to build a bounded candidate set. It then asks Groq to rank the supplied candidate IDs and explain why a candidate may be the same incident or a related incident.

- The server controls the candidate IDs that Groq is allowed to return.
- Candidate details are loaded from PostgreSQL; model output is not treated as database truth.
- Free-text excerpts are length-limited and common email and phone patterns are redacted before leaving the server.
- Returned IDs are checked against the supplied shortlist. Anything outside it is discarded.
- The result labels include `possible_same_incident` and `related_incident`, with `high`, `medium` or `low` relevance and a short reason.

### Analyst: semantic incident and villain linking

The Analyst linking path can use semantic retrieval backed by Gemini embeddings and pgvector.

1. The backend prepares incident text for embedding.
2. The backend calls Google's Gemini embedding API using the configured `GEMINI_EMBEDDING_MODEL` (default: `gemini-embedding-2`).
3. Gemini returns a numerical embedding. The configured implementation requests **768 dimensions**.
4. The backend stores the vector in PostgreSQL in the `incident_embeddings` table. The PostgreSQL `vector` extension, provided by pgvector, supplies the vector data type and similarity operations.
5. When linking an incident, the backend generates a query embedding and uses pgvector cosine-distance retrieval to find semantically similar stored incident vectors. The retrieval path also applies contextual information such as location and observation time.
6. The backend assembles related incident and villain candidates. Groq is then used for LLM-based comparison and structured suggestions where configured by the workflow.
7. The server validates returned identifiers and persists suggestions as `suggested`. Only an analyst can confirm or reject them.

**Who does what:** Gemini creates embeddings; pgvector stores vectors and performs vector similarity search inside PostgreSQL; Groq performs LLM-based ranking/reasoning and returns structured suggestions. pgvector does not generate embeddings, and Gemini does not make the final analyst decision.

**Fallback:** if Gemini credentials or semantic retrieval are unavailable, the relevant linking path can use its configured non-semantic retrieval fallback. That fallback is not equivalent to a populated or functioning vector index. A database can have the migration applied while still having few or no incident vectors indexed.

**Corroboration:** the server counts support only from **confirmed** links on distinct retrieved cases. Suggested and rejected links never count as evidence.

**Failure handling:** provider rate limit → 429 with `Retry-After`; timeout → gateway timeout/error handling; provider or invalid-response error → 502. Manual grouping and the local classifier remain separate from the external embedding and LLM providers.

---

## 10. Machine learning

### Threat classifier

| Item | Detail |
|---|---|
| Task | Four-class classification: Low, Medium, High, Critical |
| Numeric features | `impact_level` (1–10), `energy_intensity` (0–10), `previous_related_incidents`, `incident_frequency_7d`, `verified_evidence_count`, `source_reliability` (0–1) |
| Categorical features | `ability_category`, `incident_type` (one-hot, unknown categories ignored) |
| Model | `RandomForestClassifier(n_estimators=200, class_weight="balanced", random_state=42)` in a scikit-learn pipeline |
| Calibration | `CalibratedClassifierCV`, isotonic, with `GroupKFold` (4 folds) so related rows never straddle a fold |
| Split | Group-aware 80/20 validation split, plus a separate 480-row holdout from groups never seen in training. Training stops if groups overlap. |
| Output | `suggested_level`, `confidence`, per-class probabilities, `model_version`, `review_required` |
| Review rule | `review_required` is true when confidence is below 70% or the level is High or Critical |
| Artifact | `joblib` file in `backend/app/ml/trained_models/`, written atomically. `model_version` is `rf200-isotonic-v1-` plus a hash of the training file. |

**Server-derived features.** The analyst enters impact, energy, reliability, ability category and incident type, then selects verified reports and any related **distinct** incident IDs. The server counts those cases, how many occurred in the seven days up to the current incident, and how many current witness accounts were marked verified. An unknown observation date gives zero time-qualified cases.

**Decision rule.** The suggestion is advisory. The analyst picks the final level and gives a reason. Both the machine suggestion and the analyst decision are saved, and an analyst decision is required to publish any level.

`python -m app.ml.train` fits the model, prints a report and writes `data/evaluation/threat_metrics.json`. Retrain after changing the dataset or the scikit-learn version. `/readyz` fails if the model file is missing.

---

## 11. Leader dashboard and heat map

**Incident list.** Sorted by observation time with unknown times last. Filters: location text, borough, date interval, threat level, review state, linking disposition. Each row shows classification, linking and reassessment state.

**Villain leads.** Selecting a villain opens a dossier with confirmed incident associations and the latest linked observation time. Suggested and rejected links are excluded from lead counts. The dashboard separates current links from prior decisions awaiting reassessment.

**Heat map.** Uses the same active filters as the list.

| Item | Detail |
|---|---|
| Grid | 0.025° cells over NYC |
| Zone level | Highest saved level among the zone's mapped incidents |
| Colours | Green = Low, yellow = Medium, red = High or Critical, gray = Unclassified |
| Pending cases | A prior approved threat still colours the zone. The tooltip counts pending reassessments. |
| Position order | Recorded coordinates first, then approximate reference points for known places, then borough centres |
| Unmapped | Cases with no usable location stay in the list and are counted beneath the map |
| Tiles | OpenStreetMap when online. The incident overlays still render when tiles are unavailable. |

---

## 12. Synthetic dataset

All data is fictional and clearly labelled. `data/generate_dataset.py` is seeded and reproducible.

| Data | Amount |
|---|---|
| Villain profiles | 24 (8 campaign villains such as Flux Warden and Glass Choir, plus 16 others) |
| Incidents | 192 |
| Original reports | 288 |
| Confirmed historical links | 120 |
| ML development rows | 2,400 (`training_data.csv`) |
| ML holdout rows | 480 (`evaluation/holdout_incidents.csv`) |

**Design.** Each campaign fixes an ability signature, incident type, area and several phrasings; some incidents are unrelated noise, and rows are split by campaign and template **group**, so the holdout contains patterns the model never saw.

`seed_db` loads the archive and can be rerun. To regenerate the fixtures run `python ../data/generate_dataset.py` from `backend/`, then retrain and seed a fresh development database.

---

## 13. Evaluation

Metrics are computed by `app.ml.train` on the fictional data and written to `data/evaluation/threat_metrics.json`. They show behaviour on this simulation only, and they change whenever you retrain.

| Measure | Validation (500 rows) | Synthetic holdout (480 rows) |
|---|---|---|
| Macro-F1 | 0.68 | 0.79 |
| Within-one-level accuracy | 0.99 | 1.00 |
| Recall: Low / Medium / High / Critical | 0.91 / 0.60 / 0.52 / 0.73 | 0.83 / 0.73 / 0.73 / 0.86 |

The report also records the confusion matrix, log loss and four calibration bins (mean confidence against observed accuracy). Values above are from the supplied training run.

---

## 14. API reference

All endpoints except `/auth/register`, `/auth/login`, `/healthz` and `/readyz` require `Authorization: Bearer <token>`. Interactive docs are served at `/docs` in development and disabled in production.

### Health and authentication

| Method and path | Result |
|---|---|
| `GET /healthz` | Process is alive |
| `GET /readyz` | Ready only when required production configuration, the latest migration and the model artifact are available (see the current health route implementation) |
| `POST /auth/register` | Create a **reporter** account |
| `POST /auth/login` | Exchange credentials for a token and server session |
| `POST /auth/logout` | Revoke this session |
| `GET /auth/me` | Current account and role |

### Reporter

| Method and path | Result |
|---|---|
| `POST /reports` | Submit `account` (up to 20,000 characters), optional `location`, optional `observed_at` with an offset |
| `GET /reports/me` | The caller's reports, newest first |
| `GET /reports/{report_id}` | One of the caller's reports, or 404 |

### Investigator

| Method and path | Result |
|---|---|
| `GET /investigator/reports` | Unassigned report queue, newest first. Accepts `limit` and `before_id`. |
| `GET /investigator/reports/{report_id}` | Original account, observation time, location and assignment |
| `POST /investigator/reports/{report_id}/matches` | Ranked matches, reasons and database-sourced details |
| `POST /investigator/reports/{report_id}/incident` | Create an incident and attach the report. Accepts `additional_report_ids`. |
| `PUT /investigator/reports/{report_id}/incident` | Assign the report to `incident_id`. Repeating is safe; a different assignment returns 409. |
| `GET /investigator/incidents/{incident_id}` | Incident metadata, summary and separately preserved reports |

### Analyst

| Method and path | Result |
|---|---|
| `GET /analyst/incidents` | Review queue. Use `state=pending\|reviewed\|all`, `limit`, `offset`. |
| `GET /analyst/incidents/{incident_id}` | Case, original reports, previous assessments and villain links |
| `POST /analyst/incidents/{incident_id}/assessments` | Generate and save a classifier suggestion |
| `POST /analyst/incidents/{incident_id}/assessments/{assessment_id}/review` | Confirm or reject a threat suggestion |
| `POST /analyst/incidents/{incident_id}/link-suggestions` | Generate related cases and store suggested villain links |
| `POST /analyst/incidents/{incident_id}/links/{link_id}/review` | Confirm or reject a villain suggestion |
| `PUT /analyst/incidents/{incident_id}/linking-status` | Record `linked`, `unknown` or `unlinked` with a reason |

### Leader

| Method and path | Result |
|---|---|
| `GET /leader/incidents` | Filtered and sorted incident list |
| `GET /leader/incidents/{incident_id}` | Original reports, approved assessments and confirmed link history |
| `POST /leader/incidents/{incident_id}/reassessment` | Return a case to the analyst queue with a reason |
| `GET /leader/villains` | Search profiles with confirmed association counts |
| `GET /leader/villains/{villain_id}` | Dossier with counts and latest linked incident time |
| `GET /leader/heatmap` | Incident points and aggregated zones for the active filters |

### Administrator

| Method and path | Result |
|---|---|
| `GET /admin/users` | Search accounts (`q`, `offset`), 25 per page |
| `POST /admin/users` | Create an `investigator`, `analyst` or `leader` account |

Writes are capped at 256 KiB. Validation errors do not echo submitted values. Every response carries `X-Request-ID`.

---

## 15. Complete local setup

The release is tested with **Python 3.14.7** and **Node.js 24**. The commands below are for Windows PowerShell; on macOS or Linux use the matching `.venv/bin/python` paths and `npm`.

### 1. PostgreSQL and pgvector

Install PostgreSQL and ensure the pgvector extension is available on the server. Create the local role and database:

```sql
CREATE ROLE flame_app LOGIN;
\password flame_app
CREATE DATABASE flame_threat OWNER flame_app;
```

Before running the application migrations, enable the `vector` extension in the `flame_threat` database using a database role permitted to create extensions:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Verify that the extension is installed before relying on semantic retrieval. The exact extension-installation step can vary by local PostgreSQL distribution; installing the Python `pgvector` package alone does not install the PostgreSQL server extension.

### 2. Backend environment

```powershell
Set-Location backend
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Open `backend/.env`, set `PGPASSWORD` to the `flame_app` password and paste the generated value into `JWT_SECRET`. Leave hosted-only URL/origin settings empty for local work unless your `.env.example` specifies otherwise. Set `GEMINI_API_KEY` for semantic embedding generation and `GROQ_API_KEY` for LLM ranking/reasoning. For a local PostgreSQL installation, make sure the pgvector extension is installed and enabled in the database before applying the embedding migration.

| Setting | Meaning |
|---|---|
| `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` | Local PostgreSQL connection |
| `DATABASE_URL` | Full URL; takes priority and is required in production |
| `MIGRATION_DATABASE_URL` | Optional separate credential for migrations |
| `JWT_SECRET`, `JWT_TTL_MINUTES` | Signing secret (32+ bytes) and token lifetime |
| `GROQ_API_KEY`, `GROQ_MODEL` | Optional Groq-powered ranking/reasoning. The model defaults to `openai/gpt-oss-20b` and must support JSON Schema output. |
| `GEMINI_API_KEY`, `GEMINI_EMBEDDING_MODEL` | Gemini embedding credentials and model. The model defaults to `gemini-embedding-2`; the application requests 768-dimensional vectors. |
| pgvector | PostgreSQL extension required for vector storage and cosine-distance retrieval. Enable it in the target PostgreSQL database before using semantic retrieval. |
| `APP_ENV` | `development` or `production` |
| `FRONTEND_ORIGINS` | Comma-separated exact browser origins |

Never commit `.env`, Groq or Gemini keys, database URLs or JWT secrets.

### 3. Create tables, train, seed, create the administrator

Run from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m scripts.init_db
.\.venv\Scripts\python.exe -m app.ml.train
.\.venv\Scripts\python.exe -m scripts.seed_db
.\.venv\Scripts\python.exe -m scripts.create_admin admin_demo
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Role scripts are also available: `scripts.create_investigator`, `scripts.create_analyst` and `scripts.create_leader`, each taking a username and prompting for a password. API docs: <http://127.0.0.1:8000/docs>.

### 4. Frontend

In a second terminal:

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open <http://127.0.0.1:5173>.

### 5. Walk through the demo

1. Register a reporter, submit an account and open it under **My reports**.
2. Sign in as the administrator and create an investigator, an analyst and a leader.
3. As the investigator, create a case from the report and optionally attach a second witness account.
4. As the analyst, approve a classification. Confirm a villain suggestion or record **Villain unknown** or **Unlinked** with a reason. The case becomes **Analyst reviewed** when both decisions are current.
5. As the leader, filter incidents, open a villain lead, find the case on the map and request reassessment. The analyst sees it in the queue.

If the site loads but every action shows an error, the API is not running or `PGPASSWORD` is wrong. Check the API window first.

---

## 16. Deployment

Deploy the merged `main` branch in this order: **Neon** (database), **Render** (API), **Vercel** (website), then tell Render the Vercel address. Free tiers sleep when idle; the first request can take about a minute.

| Component | Platform | Configuration |
|---|---|---|
| Database | Neon | PostgreSQL database with pgvector enabled. Use the connection URL arrangement required by the current backend configuration; where separate variables are configured, use the pooled application URL for `DATABASE_URL` and the direct/unpooled URL for `MIGRATION_DATABASE_URL`. Keep Neon’s required SSL query parameters. |
| API | Render (blueprint in `render.yaml`, service `flame-threat-api`, free plan, Python 3.14.7) | Build installs packages and trains the classifier. Start applies migrations, then starts Uvicorn. Health check on `/readyz`. |
| Website | Vercel | Root directory `frontend`, Vite preset, Node 24, `VITE_API_URL` = the Render origin |

| Variable | Where | Value |
|---|---|---|
| `DATABASE_URL` | Render | Neon application connection URL (pooled if that is what the service configuration specifies) |
| `MIGRATION_DATABASE_URL` | Render | Neon direct/unpooled URL for schema migrations, when configured |
| `JWT_SECRET` | Render | Generated automatically |
| `APP_ENV` | Render | `production` (set by the blueprint) |
| `GROQ_API_KEY` | Render | Optional; enables Groq ranking/reasoning |
| `GEMINI_API_KEY` | Render | Required for live Gemini embedding generation |
| `GEMINI_EMBEDDING_MODEL` | Render | `gemini-embedding-2` unless explicitly overridden |
| `FRONTEND_ORIGINS` | Render | Exact Vercel address: scheme and host only, no path and no trailing slash |
| `VITE_API_URL` | Vercel | Render origin (HTTPS, no `/api`). The Vercel build fails on purpose if it is wrong. |

Create the first administrator once from your own machine after the first successful Render start. Full steps, credential separation, the multi-device smoke test and rollback notes are in [DEPLOYMENT.md](DEPLOYMENT.md).

---

## 17. Testing and CI

Run from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m app.ml.train
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
$env:FLAME_TEST_POSTGRES = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
Remove-Item Env:FLAME_TEST_POSTGRES
```

The default run uses a temporary SQLite database. With `FLAME_TEST_POSTGRES=1` the suite applies the real migrations in a temporary PostgreSQL schema that it creates and removes, so the application role needs permission to create schemas. Ranking tests use mocked Groq responses and need no API key.

Run from `frontend/`:

```powershell
npm.cmd ci
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd run test:e2e
npm.cmd audit --audit-level=high
```

| Suite | What it checks |
|---|---|
| `test_reporter` | Registration, login, role guards, report ownership, preserved witness text, token revocation, invalid requests, shared rate limits |
| `test_investigator` | Queue, grouping, existing-case assignment, duplicate-assignment prevention, PostgreSQL full-text retrieval |
| `test_analyst` | Classifier probabilities, approval and rejection, stale evidence, confirmed-link corroboration |
| `test_groq_ranking` | Validated suggestions, fabricated IDs dropped, timeouts and rate limits |
| `test_leader` | Filters, ordering, villain counts and dossiers, zone colours, unknown locations, linking dispositions, reassessment |
| `test_ml` | Trained model probabilities and level differentiation |
| `test_release` | Migrations from empty and upgrade paths, reruns, seed repeatability, production configuration, CORS preflight, security headers, readiness |
| Playwright `browser-flow` | A responsive browser walkthrough across all roles |

**CI.** `.github/workflows/ci.yml` (**Verify release**) runs on pull requests to `main`, pushes to `main` and manual dispatch. It starts PostgreSQL 17, trains the model, runs the backend tests, builds the frontend, installs Chromium and runs the browser test. Allow 10–20 minutes. No cloud credentials are needed.

---

## 18. Security and resilience

| Situation | Behaviour |
|---|---|
| Expired, invalid or revoked token | HTTP 401. The UI clears the session and offers sign-in. |
| Too many requests | PostgreSQL-backed counters; HTTP 429 with `Retry-After` |
| Oversized or malformed request | 256 KiB cap even when streamed (413); validation errors do not echo values |
| Database trouble | Safe error with a request ID; temporary connection failures return 503; query parameters are hidden in logs |
| Hosted browser access | Exact-origin CORS allow-list, TLS required for remote PostgreSQL in production, security headers on the API and on Vercel |
| Stale evidence or conflicting assignment | Records are locked, conflicting reassignment is refused, approval of an out-of-date draft is rejected |
| Groq failure or fabricated IDs | Retryable error or empty selection; model output never writes to the database |
| Browser network failure | Readable error messages; saves are explicit, so the user can check the record before retrying |
| Missing map data or tile outage | Incidents stay in the table, unmapped records are counted, overlays remain |
| Partial startup | `/healthz` for liveness; `/readyz` checks the secret, latest migration and model |

Details and the files behind each row are in [RELEASE_CHECKS.md](RELEASE_CHECKS.md).

---

## 19. Known limitations

- All data is fictional. Reported metrics describe the simulation, not real-world accuracy.
- The classifier can recover the generator's labelling rule. Group-separated splits reduce this effect but do not remove it.
- Investigator matching uses PostgreSQL full-text and contextual candidate retrieval before Groq ranking; it is not the same as the Analyst semantic retrieval path.
- Analyst semantic retrieval depends on Gemini credentials, the configured embedding model, migration `006_incident_embeddings.sql`, pgvector being enabled in PostgreSQL, and incident vectors having been indexed. A migrated database does not automatically mean every historical incident already has an embedding.
- Semantic similarity is a retrieval aid, not proof that two incidents are connected. Groq suggestions remain unconfirmed until an analyst reviews them.
- Groq output is not deterministic across model versions. Server-side ID validation bounds the failure mode but does not guarantee correct reasoning.
- The ranking cache is per backend process and lasts up to ten minutes.
- A browser reload requires sign-in again, and tokens issued before migration 005 are invalid.
- Heat-map positions without recorded coordinates are approximate reference points for known places or boroughs.
- Free hosting tiers cold-start after idle periods.
- The default local tests use SQLite for speed; the PostgreSQL option covers the real migrations.

---

## 20. Further documentation

- [Team setup and exact Git commands](TEAM_SETUP.md)
- [Neon, Render and Vercel deployment](DEPLOYMENT.md)
- [Release checks and error handling](RELEASE_CHECKS.md)

---

## 21. Acknowledgements

Thanks to the DEV OR DIE Web Development team at Culrav-Avishkar, MNNIT Allahabad, for the problem statement. Characters and setting belong to their respective owners and are used only within the context of the contest.