# The Flame Threat Database

The Flame Threat Database connects reporter, investigator, analyst, leader, and administrator workspaces. All roles use a single React application, FastAPI backend, and PostgreSQL database. The system preserves original eyewitness accounts through incident grouping and subsequent review.

- [Complete local setup](#complete-local-setup)
- [Team setup and exact Git commands](TEAM_SETUP.md)
- [Neon, Render, and Vercel deployment](DEPLOYMENT.md)
- [Release checks and error handling](RELEASE_CHECKS.md)

The release is tested with Python 3.14.7 and Node.js 24. Use PostgreSQL for a shared deployment. Browser tests can use an isolated SQLite file for quick local checks.

## Set up PostgreSQL

Open SQL Shell (psql) as your local PostgreSQL administrator and run the following once. Choose a new local password when prompted.

```sql
CREATE ROLE flame_app LOGIN;
\password flame_app
CREATE DATABASE flame_threat OWNER flame_app;
```

If your local database or application role already exists, enter its settings in the next step. PostgreSQL must be running and accepting connections.

## Set up and run the backend

In PowerShell, change to the project root. Use `py -3` or an installed Python interpreter path if your `python` command points to the Windows Store.

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Open `backend/.env`. Set `PGPASSWORD` to your local application-role password and paste the generated value into `JWT_SECRET`. If a value includes special dotenv characters, single-quote it and escape embedded single quotes with a backslash. Environment variables take precedence over the file. Run the remaining commands from `backend/`.

```powershell
.\.venv\Scripts\python.exe -m scripts.init_db
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Try the reporter workflow

1. Open [FastAPI docs](http://127.0.0.1:8000/docs). Use **Try it out** on `POST /auth/register`. Pick a username of 3–64 ASCII letters, digits, or underscores and a password of 12–128 characters.
2. Use the same JSON credentials on `POST /auth/login`. Copy the `access_token`, click **Authorize**, and paste the token by itself.
3. Submit through `POST /reports`.

   ```json
   {
     "account": "I saw the lights flicker twice near the east entrance.",
     "location": "Baxter Building, east entrance"
   }
   ```

4. Note the returned ID. Check `GET /reports/me` and `GET /reports/{report_id}`. The report should have status `submitted` and `observed_at` should be null. If you provide an observation time, include an offset, such as `2026-12-01T20:00:00+05:30`.
5. Restart the API and retrieve the same report. Use the Swagger **Logout** control to clear its token, register a second reporter, and authorize with their token. Their report list should be empty and the first reporter's ID should return HTTP 404.

## Run automated checks

Run these from `backend/`. The default test uses temporary SQLite. The PostgreSQL option applies the real migrations in a temporary schema that it creates and removes. Use a local development database where the application role can create schemas.

```powershell
.\.venv\Scripts\python.exe -m app.ml.train
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
$env:FLAME_TEST_POSTGRES = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
Remove-Item Env:FLAME_TEST_POSTGRES
```

The PostgreSQL suite checks upgrades from the reporter and investigator schemas, including preservation of existing assignments and original report text. The ranking tests use mocked Groq responses, so running them requires no API key.

## Run the investigator workspace

Run `python -m scripts.init_db` from `backend/` using the project virtual environment. Migration `002_investigator.sql` adds the incident table and report assignment. Use a separate investigator account created through the local script. Reporter registration always creates a reporter account.

```powershell
.\.venv\Scripts\python.exe -m scripts.create_investigator investigator_demo
```

For AI ranking, set `GROQ_API_KEY` in `backend/.env` and keep it out of Git. `GROQ_MODEL` defaults to `openai/gpt-oss-20b`. Use a Groq model that supports JSON Schema structured output. The investigator can review reports and carry out either assignment action even if AI ranking is unavailable.

Keep Uvicorn running on port 8000. Open another PowerShell window in the project root, then run the following with Node.js and npm installed.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open the [web app](http://127.0.0.1:5173). Sign in with the investigator account, open an incoming report, and review the original account. Use **Generate Similar Incidents**, then inspect the suggested incident and its source reports. To confirm an assignment, click **Attach to existing incident**. To record a separate event, enter an investigator summary and click **Create incident and attach report**. Add a description, location, observation time, NYC borough, and coordinates when known.

Vite proxies local browser calls to FastAPI. In the hosted split deployment, set Vercel's `VITE_API_URL` to Render's HTTPS origin and configure the exact Vercel origin in Render's `FRONTEND_ORIGINS`. [Deployment steps](DEPLOYMENT.md)

### Investigator API

| Method and path | Result |
|---|---|
| `GET /investigator/reports` | Unassigned report queue, newest first. Accepts `limit` and `before_id`. |
| `GET /investigator/reports/{report_id}` | Original account, observation time, location, and assignment. |
| `POST /investigator/reports/{report_id}/matches` | Compare candidate incidents and return ranked matches, reasons, and database-sourced details. |
| `POST /investigator/reports/{report_id}/incident` | Create an incident and attach the current report. The request can also include `additional_report_ids`. |
| `PUT /investigator/reports/{report_id}/incident` | Assign the report to the supplied `incident_id`. Repeating the same assignment is safe. A different existing assignment returns HTTP 409. |
| `GET /investigator/incidents/{incident_id}` | Incident metadata, investigator summary, and separately preserved reports. |

Ranking compares up to 24 candidates. PostgreSQL combines full-text matches, location and time matches, and recent incidents for larger databases. The server checks all model IDs against the shortlist and loads the displayed details from PostgreSQL. Repeated searches against unchanged inputs can reuse a result for up to ten minutes per backend process. When no incidents exist, the endpoint returns an empty list without contacting Groq. The app limits free-text excerpts and redacts common email and phone patterns before sending candidate context. Use fictional or otherwise approved text for the demo.

## Run the analyst workspace

From `backend/`, install the current dependencies and apply migration `003_analyst.sql` along with earlier migrations. Train the classifier with the supplied data, load the fictional archive, and create a local analyst account.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m scripts.init_db
.\.venv\Scripts\python.exe -m app.ml.train
.\.venv\Scripts\python.exe -m scripts.seed_db
.\.venv\Scripts\python.exe -m scripts.create_analyst analyst_demo
```

Use the same frontend and sign in as the analyst. The **Awaiting review** queue shows newly created cases and reviewed cases with newly attached reports. Select a case to see the investigator summary, original accounts, prior assessments, and link decisions. A new attachment advances the evidence revision. A draft created for older evidence can be dismissed or regenerated, and confirmation requires the current evidence.

### Threat classification

Enter estimated impact (1–10), energy intensity (0–10), source reliability (0–1), ability category, and incident type. Select verified reports and enter any related **distinct** incident IDs. The server counts those cases, how many occurred during the seven days up to the current incident, and how many current witness accounts were marked verified. An unknown observed date provides zero time-qualified cases. The model produces Low, Medium, High, or Critical and a probability for each. Review the suggestion, select the final level, and enter a reason. The API saves both the machine suggestion and the analyst decision. The model's review flag is set below 70% confidence and for High or Critical. An analyst decision is required to publish any level.

The classifier uses a 200-tree balanced Random Forest, one-hot categorical encoding, and group-separated isotonic calibration. The repository includes 2,400 development rows and 480 held-out rows under `data/`. The training command writes the joblib artifact and records macro-F1, confusion matrix, per-class recall, ordinal accuracy, and calibration bins in `data/evaluation/threat_metrics.json`. Retrain locally when changing the dataset or scikit-learn version. Results measure this fictional simulation.

### Villain linking

Use **Find related incidents and villains** to compare the current case with a PostgreSQL shortlist. Groq semantically ranks archived incidents and plausible villain dossiers. The server validates candidate IDs and counts corroboration only from confirmed links on distinct retrieved cases. Stored suggestions show the witness reports and historical incident IDs used as evidence. Confirm or reject a suggestion with a reason. This uses the existing Groq configuration and PostgreSQL retrieval. The threat classifier runs locally with no Groq key.

The archive supplies 24 original fictional villain profiles, 192 incidents, 288 original reports, and 120 confirmed historical links. The seed command can be rerun. To reproduce the supplied fixtures, run `python ../data/generate_dataset.py` from `backend/`, then retrain and seed a fresh development database.

| Method and path | Analyst action |
|---|---|
| `GET /analyst/incidents` | Review queue. Use `state=pending\|reviewed\|all`, `limit`, and `offset`. |
| `GET /analyst/incidents/{incident_id}` | Open the case, original reports, previous assessments, and villain links. |
| `POST /analyst/incidents/{incident_id}/assessments` | Generate and save a classifier suggestion from reviewed features and source IDs. |
| `POST /analyst/incidents/{incident_id}/assessments/{assessment_id}/review` | Confirm or reject the threat suggestion. |
| `POST /analyst/incidents/{incident_id}/link-suggestions` | Generate related cases and store suggested villain links. |
| `POST /analyst/incidents/{incident_id}/links/{link_id}/review` | Confirm or reject a villain suggestion. |
| `PUT /analyst/incidents/{incident_id}/linking-status` | Record a linking decision of linked, unknown, or unlinked, with a reason. |

## Complete local setup

First follow [Set up PostgreSQL](#set-up-postgresql) and [Set up and run the backend](#set-up-and-run-the-backend) through filling in `backend/.env`. Then run these commands from `backend/`. The migration command applies all five schema versions in order. The seed command loads the fictional archive. The training command builds the local classifier from the supplied fixtures.

```powershell
.\.venv\Scripts\python.exe -m scripts.init_db
.\.venv\Scripts\python.exe -m app.ml.train
.\.venv\Scripts\python.exe -m scripts.seed_db
.\.venv\Scripts\python.exe -m scripts.create_admin admin_demo
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, run `npm.cmd ci` and `npm.cmd run dev` from `frontend/`. From the [web app](http://127.0.0.1:5173), the administrator can create investigator, analyst, and leader accounts. The existing role-specific provisioning scripts are also available, including `python -m scripts.create_leader leader_demo`. Reporters register through **Create a reporter account**. Sign in under each test account to work through the demo.

1. Submit an eyewitness account as a reporter and open it in **My reports**.
2. Sign in as an investigator, create a case from that report, and optionally submit and attach a second witness account.
3. Sign in as an analyst and approve a classification. Confirm a villain suggestion, or record **Villain unknown** or **Unlinked** with a reason. The case becomes **Analyst reviewed** when both decisions are current.
4. Sign in as the leader, filter the incident list, open a villain lead, inspect the evidence, and request reassessment with a reason. An investigator can also send a case back to the analyst queue by attaching a new report. The prior approved assessment and link history are retained.

Use a configured `GROQ_API_KEY` for live semantic suggestions. The investigator can create or attach an incident, and the analyst can run the local classifier and record a linking disposition, while Groq is unavailable.

### Leader dashboard

The incident list sorts by observation time, with unknown times last. It filters by location text, borough, date interval, threat, review state, and linking disposition. Selecting a villain shows the dossier and the incident history associated with confirmed links. The dashboard distinguishes current links and prior decisions that are awaiting reassessment. Suggested and rejected links are excluded from lead counts.

The NYC heat map uses the same active filters as the incident list. Each grid zone takes the highest saved level among its mapped incidents. Green represents Low, yellow Medium, red High or Critical, and gray Unclassified. A prior approved threat still colors the zone while a case awaits review. The zone tooltip counts pending reassessments. Recorded coordinates take priority, followed by approximate reference points for known places or boroughs. Cases without a usable location remain in the list and are counted beneath the map. The Leaflet base map requests tiles from OpenStreetMap when online. The incident overlays also render when tiles are unavailable.

| Method and path | Leader action |
|---|---|
| `GET /leader/incidents` | Filter and sort the incident list, with classification, linking, and reassessment state. |
| `GET /leader/incidents/{incident_id}` | Read original reports, approved assessments, and confirmed link history. |
| `POST /leader/incidents/{incident_id}/reassessment` | Return a case to the analyst queue with a reason. |
| `GET /leader/villains` | Search profiles and count the confirmed incident associations for each villain. |
| `GET /leader/villains/{villain_id}` | Open a dossier with counts and the latest observed linked incident time. |
| `GET /leader/heatmap` | Retrieve incident points and aggregated zones using the incident filters. |

The source folders are `backend/app/` for APIs, models, RAG and ML, `backend/scripts/sql/` for migrations, `backend/tests/` for tests, `frontend/src/` for role workspaces and shared UI, and `data/` for generated fixtures and classifier evaluation.
