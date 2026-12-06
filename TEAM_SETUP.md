# Team Setup and GitHub Workflow

This guide describes the **integrated Flame Threat Database project**,
its actual team ownership, and the workflow for setting up a development
copy.

> **Important:** This guide reflects the branches used in the completed
> integration. It does not describe the older `team/frontend-design` or
> `team/react-workflows` split. The frontend work was delivered on
> `team/new-frontend`.

## 1. Project structure

The project is a full-stack application:

  ------------------------------------------------------------------------
  Area                    Technology               Responsibility
  ----------------------- ------------------------ -----------------------
  Frontend                React, Vite              Role-based user
                                                   interface

  Backend                 FastAPI, Python          API, authentication,
                                                   business logic and
                                                   workflows

  Database                PostgreSQL on Neon       Persistent application
                                                   data

  Vector search           pgvector                 Stores and searches
                                                   numerical embeddings in
                                                   PostgreSQL

  Embeddings              Google Gemini API        Converts incident text
                          (`gemini-embedding-2`)   into 768-dimensional
                                                   vectors

  LLM reasoning           Groq API                 Ranks and explains
                                                   candidate incident
                                                   matches and generates
                                                   AI suggestions

  Threat classification   Python ML model          Produces threat-level
                          (scikit-learn)           predictions from
                                                   incident assessment
                                                   features

  Frontend hosting        Vercel                   Hosts the React
                                                   application

  Backend hosting         Render                   Hosts the FastAPI
                                                   service
  ------------------------------------------------------------------------

### How the AI/search components work

1.  The backend sends incident text to the Gemini embedding model.
2.  Gemini returns a numerical embedding. Gemini creates the vector;
    pgvector does not.
3.  The backend stores the embedding in PostgreSQL using the pgvector
    extension.
4.  For semantic retrieval, the backend submits a query vector and
    pgvector finds nearby stored vectors using vector-distance search.
5.  The backend prepares and reranks candidate records. Groq is then
    used for LLM-based comparison/reasoning and structured suggestions
    where the workflow calls for it.

**Important workflow distinction:** Analyst villain-linking uses
semantic/vector retrieval. Investigator report matching uses keyword and
contextual candidate retrieval followed by reranking and Groq
evaluation; do not assume every Investigator search uses Gemini
embeddings.

## 2. Actual team ownership and branches

These are the branch names used in the integration:

  ------------------------------------------------------------------------
  Branch                  Owner / area            Main responsibility
  ----------------------- ----------------------- ------------------------
  `team/backend-db`       Backend and database    Database models and
                                                  migrations,
                                                  configuration, database
                                                  integration, embedding
                                                  configuration/indexing
                                                  hooks, backend services
                                                  and dependencies

  `team/rag-and-tests`    RAG and tests           Embedding client,
                                                  pgvector retrieval,
                                                  reranking,
                                                  Investigator/Analyst
                                                  retrieval workflows and
                                                  related tests

  `team/new-frontend`     Frontend                Integrated React/Vite
                                                  frontend, role screens,
                                                  shared UI, API client
                                                  and browser workflow
                                                  tests

  `team/ml`               Machine learning        Threat classifier
                                                  source,
                                                  training/evaluation
                                                  assets and ML tests

  `team/integrator`       Integration and         CI, hosting
                          deployment              configuration,
                                                  deployment
                                                  documentation, release
                                                  checks and integration
                                                  coordination
  ------------------------------------------------------------------------

The frontend was handled as one integrated contribution on
**`team/new-frontend`**. Do not split it into the old
`team/frontend-design` and `team/react-workflows` branches.

The RAG implementation is owned by **`team/rag-and-tests`**, not folded
into the backend/database branch. It depends on backend configuration
and database support, so the two areas must be integrated together.

`team/ml` was not changed as part of the later frontend/RAG/pgvector
integration described by the release handoff. Keep ML ownership separate
unless a future task explicitly changes it.

## 3. Clone the repository

Install Git, Python, Node.js (with npm), and PostgreSQL if you are
running the database locally. Then clone the repository:

``` powershell
git clone https://github.com/akshatawasthi14/The-Flame-Threat-Database.git flame-git
Set-Location .\flame-git

git switch main
git pull --ff-only origin main
```

Check the current branch and working tree:

``` powershell
git status -sb
git branch -a
```

Use the repository's `README.md` as the source of truth for the current
local installation commands and required versions. Do not copy an old
release ZIP over your Git checkout.

## 4. Configure local environment variables

Create local environment files from the checked-in examples:

``` powershell
Copy-Item .\backend\.env.example .\backend\.env
Copy-Item .\frontend\.env.example .\frontend\.env
```

If a local `.env` already exists, do not overwrite it. Edit it instead.

Configure local development values in `backend/.env`, including:

-   A local PostgreSQL connection string.
-   A strong local JWT/authentication secret.
-   `GROQ_API_KEY` for Groq-powered reasoning workflows.
-   `GEMINI_API_KEY` for creating and querying the semantic embedding
    index.
-   The embedding model setting shown in `.env.example`.

Configure the frontend API base URL in `frontend/.env` according to
`frontend/.env.example`.

**Never commit `.env` files, API keys, database URLs, JWT secrets, or
other credentials.** Use local development credentials for local
testing. Do not point tests or experiments at the production Neon
database.

A Gemini key is needed for real embedding generation and semantic
indexing. If Gemini is unavailable, the application may use its
configured non-semantic fallback for relevant retrieval paths; this is
not the same as having a populated semantic index. Groq credentials are
needed for the Groq-powered reasoning workflows.

## 5. Database and pgvector

The application database is PostgreSQL. The semantic search feature
additionally requires the PostgreSQL `vector` extension provided by
pgvector.

-   Run the numbered database migrations using the repository's
    documented migration command.
-   The migration that creates the incident embedding table enables/uses
    the vector extension.
-   A PostgreSQL instance used for vector tests must have pgvector
    installed and available.
-   SQLite-based tests do not prove that PostgreSQL vector operations
    work.
-   When setting up a fresh development database, apply migrations
    before running workflows that depend on the new schema.
-   Run the embedding backfill command documented in the
    README/deployment guide when a database has existing incidents that
    need indexing.

Do not run seed or backfill commands against production unless the task
specifically requires it and the operator has verified the target
database. Never paste database credentials into chat, issues, or
commits.

## 6. Install dependencies and run the application

Follow the exact commands in the current `README.md` under local setup.
The general setup consists of:

1.  Create and activate a Python virtual environment in `backend`.
2.  Install the backend requirements (including development requirements
    when running tests).
3.  Configure and migrate a local PostgreSQL database with pgvector
    available.
4.  Train or prepare the threat-classification model if the README says
    the local setup requires it.
5.  Start the FastAPI backend using the documented command.
6.  Install frontend dependencies with `npm ci`.
7.  Start the Vite frontend using the documented npm script.

Do not assume that a command from an old release guide still matches the
current repository. Check `README.md`, `backend/requirements*.txt`, and
`frontend/package.json` if a script or dependency has changed.

## 7. Testing

Run tests against a **development/test database**, never the production
database.

### Backend

From the `backend` directory, use the virtual environment's Python
executable and the test command documented in the README. For the full
PostgreSQL suite, configure `FLAME_TEST_POSTGRES` only when connected to
a disposable test database with the permissions required by the tests.

The SQLite/default test path can skip PostgreSQL- and pgvector-specific
tests. A passing SQLite suite alone does not validate vector storage or
similarity queries.

### Frontend

From the `frontend` directory:

``` powershell
npm.cmd ci
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd run test:e2e
```

Run any additional lint, audit, or test scripts that are present in
`frontend/package.json`.

### Before requesting review

``` powershell
git status --short
git diff
```

Confirm that: - Your changes are limited to your assigned area, except
for changes agreed with the relevant owner. - No `.env`, secrets,
virtual environments, `node_modules`, build output, generated model
files, or test artifacts are staged. - Relevant tests have been run and
their results are included in the pull request.

## 8. Branch and pull-request workflow

For new work, branch from the latest `main`:

``` powershell
git switch main
git pull --ff-only origin main
git switch -c team/short-description
```

Use the existing ownership branches only when continuing work that
belongs on them. Otherwise, use a clearly named task branch and
coordinate with the owner.

Make focused commits and push your branch:

``` powershell
git status --short
git add <your-files>
git diff --cached
git commit -m "Describe the change"
git push -u origin team/short-description
```

Open a pull request into `main` and include: - What changed and why. -
Which files or areas changed. - Commands/tests run and their actual
results. - Any migrations, environment variables, or deployment steps
required.

Do not claim a test passed if it was skipped. In particular, identify
tests skipped because PostgreSQL/pgvector was unavailable.

## 9. Integration and release

The integrator coordinates dependent branches and verifies the combined
application. The backend/database and RAG work are interdependent;
integrate and test them together. The frontend contribution is the
`team/new-frontend` branch.

The completed integration history included the backend/database,
RAG/tests, frontend and integrator contributions. The ML branch remained
unchanged in that integration.

For future integrations:

1.  Fetch the latest remote branches.
2.  Confirm each contributor's branch and test results.
3.  Merge reviewed branches into a dedicated integration branch,
    preserving contributor commits.
4.  Resolve conflicts with the relevant file owner; do not silently
    overwrite another team's work.
5.  Run the complete backend, PostgreSQL/pgvector and frontend checks on
    the assembled branch.
6.  Verify that secrets and generated artifacts are not tracked.
7.  Open a pull request from the integration branch into `main`.
8.  Wait for CI and review before merging.
9.  Deploy only from the approved `main` commit, following
    `DEPLOYMENT.md`.

Use the current `DEPLOYMENT.md`, `RELEASE_CHECKS.md`, `render.yaml`,
`.github/workflows/ci.yml`, and frontend hosting configuration for the
exact deployment process. This team guide explains ownership and
development workflow; it is not a replacement for the deployment
runbook.

## 10. Quick reference

-   **Frontend branch:** `team/new-frontend`
-   **Backend/database branch:** `team/backend-db`
-   **RAG and tests branch:** `team/rag-and-tests`
-   **ML branch:** `team/ml` (unchanged in the later integration)
-   **Integrator branch:** `team/integrator`
-   **Embeddings:** generated by Gemini
-   **Vector storage and similarity search:** PostgreSQL with pgvector
-   **LLM reasoning and suggestions:** Groq
-   **Frontend hosting:** Vercel
-   **Backend hosting:** Render
-   **Database hosting:** Neon PostgreSQL
