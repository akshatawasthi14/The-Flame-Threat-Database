# Team setup and GitHub handoff

Use the ZIP as a read-only copy of the assembled release. Build and test it locally as a whole. When your team is ready to publish, each teammate imports only the files assigned to them, makes their own commits, and pushes their branch. The integrator combines those branches during one handoff.

## 1. Assign owners before anyone copies files

| Owner | Files | Responsibility |
|---|---|---|
| Frontend design | `frontend/index.html`, `frontend/src/index.css`, `frontend/src/components/` | Layout, responsive styling, and the visual map component |
| Backend and database | `backend/` except `backend/app/ml/` and `backend/tests/test_ml.py` | API, auth, database migrations, RAG, provisioning scripts, and backend workflow tests |
| React workflows | `frontend/src/App.jsx`, `frontend/src/main.jsx`, `frontend/src/pages/`, `frontend/src/services/`, `frontend/src/utils/`, Vite and npm files, Playwright config and browser tests | Role screens, state, API integration, and browser automation |
| ML | `backend/app/ml/` source, `backend/tests/test_ml.py`, `data/` | Dataset generation, classifier training, inference, and recorded evaluation |
| Integrator | Root documentation and ignore file, `.github/`, `render.yaml`, `frontend/vercel.json`, `frontend/.env.example` | Repository bootstrap, integration, CI, and deployment |

The first and third assignments deliberately distinguish UI presentation from React workflows. The integrator can also be one of those four people. If someone else owns RAG, transfer `backend/app/rag/` and `backend/tests/test_groq_ranking.py` before copying anything. Each person should review and test the work they actually contribute and use their own Git identity. Follow the team's course rules for disclosing AI assistance.

## 2. Verify the complete ZIP locally

1. Extract it into a folder separate from your Git clone. Open the extracted project's [local setup guide](README.md#complete-local-setup).
2. Install the backend and frontend dependencies. Configure your **local** PostgreSQL and JWT secret in `backend/.env`. Keep production database URLs and provider keys out of local tests.
3. Run migrations, train the model, and seed the fictional archive as described in the README. Start both servers to check your role. The browser test can run independently on ports 8011 and 5179, using its own fixtures.
4. Run the complete checks below from the extracted project root. Set `FLAME_TEST_POSTGRES` only when connected to a development or test database whose application role can create schemas.

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m app.ml.train
$env:FLAME_TEST_POSTGRES = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
$env:PYTHON = (Resolve-Path .\.venv\Scripts\python.exe).Path
Pop-Location

Push-Location frontend
npm.cmd ci
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd run test:e2e
npm.cmd audit --audit-level=high
Pop-Location

Remove-Item Env:FLAME_TEST_POSTGRES
Remove-Item Env:PYTHON
```

Expect the backend runner to finish with `OK`, Vite to write `dist/`, and Playwright to pass the all-role browser test. Backend tests create and remove their own schemas. Playwright uses fictional data, mocked Groq responses, and intercepted map tiles. A failed test is a blocker for the final integration. Rerun the specific failing command and share its output with the owner.

## 3. Bootstrap the shared repository once

The integrator creates a GitHub repository with a `main` branch and grants each member write access. If your repository already has a useful README or commits, keep them and review the release differences. For an empty repository, initialize it with a one-line README in GitHub so everyone can branch from the same base. The integrator publishes only the ignore rules in this first commit. The release remains local until the coordinated handoff.

```powershell
git clone https://github.com/YOUR-ORG/flame-threat-database.git flame-git
Set-Location flame-git
git switch main
git pull --ff-only origin main
git config user.name "Your GitHub display name"
git config user.email "YOUR_VERIFIED_EMAIL_OR_GITHUB_NOREPLY"
```

In the integrator's clone, copy the release `.gitignore` into the repository root, stage it, and inspect the diff. If direct pushes to `main` are disabled, make a `setup/ignore-rules` branch and merge that single PR first.

```powershell
Copy-Item 'C:\release\flame-threat-database\.gitignore' .gitignore
git add -- .gitignore
git diff --cached
git commit -m "Ignore local secrets and generated files"
git push origin main
```

## 4. Set up the copy helper in each member's clone

Set the path to the extracted ZIP directory containing `backend`, `frontend`, and `data`. Run the helper from the root of your Git checkout. It copies only what you request. For ML, it skips the locally generated model and caches. Keep the rest of the release in a separate directory so tests do not depend on untracked files in your author branch.

```powershell
$Release = (Resolve-Path 'C:\release\flame-threat-database').Path
$Checkout = (Get-Location).Path

function Import-ReleasePath([string] $RelativePath) {
    $SourceItem = Get-Item -LiteralPath (Join-Path $Release $RelativePath) -Force
    if ($SourceItem.PSIsContainer) {
        $Files = Get-ChildItem -LiteralPath $SourceItem.FullName -File -Recurse -Force
    } else {
        $Files = @($SourceItem)
    }
    foreach ($File in $Files) {
        $Relative = $File.FullName.Substring($Release.Length + 1)
        if ($Relative -match '(^|[\\/])(\.venv|node_modules|dist|__pycache__|trained_models|test-results|playwright-report)([\\/]|$)' -or
            ($File.Name -match '^\.env($|\.)' -and $File.Name -ne '.env.example')) { continue }
        $Destination = Join-Path $Checkout $Relative
        New-Item -ItemType Directory -Path (Split-Path $Destination) -Force | Out-Null
        Copy-Item -LiteralPath $File.FullName -Destination $Destination -Force
    }
}

git status --short
git config --get user.name
git config --get user.email
```

Complete one copy-and-stage block at a time. Before every `git commit`, inspect `git status --short` and `git diff --cached --stat`. Use `git diff --cached` to review the content. If you staged another owner's file, unstage it with `git restore --staged -- PATH`. A partial contribution branch can have unresolved imports until the other owners' files are merged, so run your checks against the assembled copy in Section 2.

## 5. Frontend design owner

Check desktop and mobile layouts against the assembled app. In the leader workspace, verify map markers and zones, the legend, and that a wide incident table scrolls inside its panel.

```powershell
git switch main
git pull --ff-only origin main
git switch -c team/frontend-design
Import-ReleasePath 'frontend/index.html'
Import-ReleasePath 'frontend/src/index.css'
git add -- frontend/index.html frontend/src/index.css
git diff --cached --stat
git commit -m "Build responsive workspace styles and page shell"

Import-ReleasePath 'frontend/src/components'
git add -- frontend/src/components/IncidentMap.jsx
git diff --cached --stat
git commit -m "Render incident zones and markers on the NYC map"
git push -u origin team/frontend-design
```

## 6. Backend and database owner

Run the PostgreSQL suite from the assembled copy. Confirm the migration runner works from an empty database and when rerun, the earlier schemas upgrade, role guards deny cross-role calls, an old token fails after logout, and bad Groq requests have useful responses.

```powershell
git switch main
git pull --ff-only origin main
git switch -c team/backend-db

@('backend/.env.example', 'backend/requirements.txt', 'backend/requirements-dev.txt',
  'backend/app/__init__.py', 'backend/app/config.py', 'backend/app/database.py',
  'backend/app/enums.py', 'backend/app/models', 'backend/scripts') | ForEach-Object { Import-ReleasePath $_ }
git add -- backend/.env.example backend/requirements.txt backend/requirements-dev.txt backend/app/__init__.py backend/app/config.py backend/app/database.py backend/app/enums.py backend/app/models backend/scripts
git diff --cached --stat
git commit -m "Add PostgreSQL models, migrations, and provisioning"

@('backend/app/main.py', 'backend/app/http.py', 'backend/app/auth', 'backend/app/routes',
  'backend/app/schemas', 'backend/app/services') | ForEach-Object { Import-ReleasePath $_ }
git add -- backend/app/main.py backend/app/http.py backend/app/auth backend/app/routes backend/app/schemas backend/app/services
git diff --cached --stat
git commit -m "Implement role APIs and secure session handling"

Import-ReleasePath 'backend/app/rag'
Import-ReleasePath 'backend/tests/test_groq_ranking.py'
git add -- backend/app/rag backend/tests/test_groq_ranking.py
git diff --cached --stat
git commit -m "Retrieve and validate Groq incident and villain suggestions"

@('__init__.py', 'browser_server.py', 'test_reporter.py', 'test_investigator.py',
  'test_analyst.py', 'test_leader.py', 'test_release.py') | ForEach-Object {
    Import-ReleasePath ("backend/tests/" + $_)
}
git add -- backend/tests/__init__.py backend/tests/browser_server.py backend/tests/test_reporter.py backend/tests/test_investigator.py backend/tests/test_analyst.py backend/tests/test_leader.py backend/tests/test_release.py
git diff --cached --stat
git commit -m "Verify migrations, workflows, and release edge cases"
git push -u origin team/backend-db
```

## 7. React workflows owner

Run `npm.cmd ci`, `npm.cmd run build`, and `npm.cmd run test:e2e` from the assembled copy. Check that reporter signup, sign-out and role switching work, error banners show readable messages, and the tests exercise the cross-origin API connection used by the deployed frontend.

```powershell
git switch main
git pull --ff-only origin main
git switch -c team/react-workflows

@('frontend/package.json', 'frontend/package-lock.json', 'frontend/vite.config.js',
  'frontend/src/App.jsx', 'frontend/src/main.jsx', 'frontend/src/services',
  'frontend/src/utils') | ForEach-Object { Import-ReleasePath $_ }
git add -- frontend/package.json frontend/package-lock.json frontend/vite.config.js frontend/src/App.jsx frontend/src/main.jsx frontend/src/services frontend/src/utils
git diff --cached --stat
git commit -m "Connect the React app to authentication and the API"

Import-ReleasePath 'frontend/src/pages'
git add -- frontend/src/pages
git diff --cached --stat
git commit -m "Complete reporter, investigator, analyst, leader, and admin screens"

Import-ReleasePath 'frontend/playwright.config.mjs'
Import-ReleasePath 'frontend/tests'
git add -- frontend/playwright.config.mjs frontend/tests
git diff --cached --stat
git commit -m "Exercise the full role workflow in Playwright"
git push -u origin team/react-workflows
```

## 8. ML owner

Run the generator and training commands in the assembled copy. Inspect `data/evaluation/threat_metrics.json`, check group separation and class coverage, and run `python -m unittest tests.test_ml -v` from `backend/` using its virtual environment. Package the reproducible source, fixtures, and metrics. Generate the joblib file during setup or deployment.

```powershell
git switch main
git pull --ff-only origin main
git switch -c team/ml

Import-ReleasePath 'data'
git add -- data
git diff --cached --stat
git commit -m "Add fictional case records and grouped ML datasets"

Import-ReleasePath 'backend/app/ml'
Import-ReleasePath 'backend/tests/test_ml.py'
git add -- backend/app/ml backend/tests/test_ml.py
git diff --cached --stat
git commit -m "Train and verify the calibrated threat classifier"
git push -u origin team/ml
```

## 9. Integrator merges, verifies, and hands off

Ask each owner to share the branch name and their local test output. Merge the branches into one release branch, keeping the individual commits. Avoid copying the entire ZIP into this branch, because doing so can hide missing files or duplicate ownership.

```powershell
git switch main
git pull --ff-only origin main
git fetch origin --prune
git switch -c release/integration

git merge --no-ff origin/team/backend-db
git merge --no-ff origin/team/ml
git merge --no-ff origin/team/frontend-design
git merge --no-ff origin/team/react-workflows

@('README.md', 'TEAM_SETUP.md', 'DEPLOYMENT.md', 'RELEASE_CHECKS.md',
  'render.yaml', 'frontend/vercel.json', 'frontend/.env.example',
  '.github/workflows/ci.yml') | ForEach-Object { Import-ReleasePath $_ }
git add -- README.md TEAM_SETUP.md DEPLOYMENT.md RELEASE_CHECKS.md render.yaml frontend/vercel.json frontend/.env.example .github/workflows/ci.yml
git diff --cached --stat
git commit -m "Configure CI, hosting, and team release documentation"
git status --short
git log --format="%h %an <%ae> %s" --all
```

If Git reports a conflict, stop that merge and ask the relevant file owners to review it. To restart the merge after reviewing the conflict list, use `git merge --abort` while the merge is in progress. Deliberately validate the assembled branch in a clean checkout.

```powershell
git worktree add --detach ..\flame-release-check HEAD
Set-Location ..\flame-release-check
git status --short
git ls-files | Select-String '(^|/)(\.env$|node_modules/|\.venv/|[^/]+\.joblib$)'
```

The final command should produce no matches. Set up the worktree from the README and run Section 2. Return to the integration checkout, push `release/integration`, and open one PR into `main`. Review the author history and wait for **Verify release** to pass. Use GitHub's **Create a merge commit** option to retain the individual commits. After merging, follow the [deployment guide](DEPLOYMENT.md) from the merged commit.

```powershell
Set-Location ..\flame-git
git push -u origin release/integration
```

[GitHub commit attribution](https://docs.github.com/en/account-and-profile/how-tos/email-preferences/setting-your-commit-email-address) · [GitHub pull request merge strategies](https://docs.github.com/en/pull-requests/reference/pull-request-merges)
