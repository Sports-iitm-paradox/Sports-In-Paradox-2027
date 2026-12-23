# Deployment guide: Vercel + Neon only

This guide deploys Sports at Paradox 2027 without Render, Docker, Firebase, or a separate backend host.

## Architecture

Create one Neon PostgreSQL project and **two Vercel projects** from the same GitHub repository:

| Vercel project | Root Directory | Purpose |
|---|---|---|
| `sports-at-paradox-frontend` | `frontend` | React/Vite public portal and admin interface |
| `sports-at-paradox-api` | `backend` | FastAPI API deployed as a Vercel Python Function |

The backend is a FastAPI app exported as `app` from `backend/app/main.py`. Vercel detects FastAPI from `requirements.txt` and supports the `app/main.py` entrypoint. See the official [FastAPI on Vercel documentation](https://vercel.com/docs/frameworks/backend/fastapi).

Use Neon PostgreSQL in Singapore (`aws-ap-southeast-1`) and set the Vercel backend Function region to Singapore (`sin1`) so the API runs close to its database. Vercel's region documentation recommends placing Functions close to the database; the region list maps `sin1` to Singapore. Neon recommends pooled connections for web/serverless applications and direct connections for schema migrations/administrative operations. References: [Vercel Functions and regions](https://vercel.com/docs/functions/configuring-functions/region), [Vercel regions](https://vercel.com/docs/regions), [Neon connection pooling](https://neon.com/docs/connect/connection-pooling), [Neon connection methods](https://neon.com/docs/connect/choose-connection).

## Before you start

You need:

- A GitHub account/repository.
- A Vercel account.
- A Neon account.
- Git installed on Windows.
- Python 3.12 installed locally.
- Node.js 22.12 or later and npm installed locally.

Check local versions in PowerShell:

```powershell
py -3.12 --version
node --version
npm --version
git --version
```

## 1. Put the repository on GitHub

Extract the ZIP. Open PowerShell in the extracted repository root (the directory containing `README.md`, `frontend/` and `backend/`).

Create an empty GitHub repository, for example `sports-at-paradox-2027`, and then run:

```powershell
git init
git add .
git commit -m "Prepare Sports at Paradox 2027 for launch"
git branch -M main
git remote add origin https://github.com/YOUR-ORG/sports-at-paradox-2027.git
git push -u origin main
```

Replace `YOUR-ORG` with your GitHub username or organisation. Keep the repository private until you are ready to make the source public. Environment files and secrets are excluded by `.gitignore`.

The included GitHub Actions workflow runs backend tests and the frontend TypeScript/Vite production build on pushes to `main` and pull requests. Wait for the workflow to pass before treating the deployment as release-ready.

## 2. Create the Neon PostgreSQL database

1. Sign in at [Neon](https://neon.com/).
2. Create a new project named `sports-at-paradox-2027`.
3. Choose **AWS Asia Pacific (Singapore)** / `aws-ap-southeast-1`.
4. Keep the default database and role unless you have a naming convention.
5. Open the **Connect** dialog and copy both connection variants as needed:
   - **Direct / unpooled** connection: use it only from your local machine for schema initialization and administrative CLI commands.
   - **Pooled** connection: use it for the deployed Vercel API. The hostname contains `-pooler`.
6. Store these strings in a password manager. Do not paste them into source code or commit them.

Neon connection strings include SSL parameters. Copy the whole string exactly. The backend uses Psycopg 3 and SQLAlchemy and normalizes the standard `postgresql://` URL automatically.

## 3. Initialise the empty production database and create the first Core account

Do this **before deploying the backend**. The API does not create tables or seed records during import or requests. The database is intentionally empty: no sports, events, fixtures, results, announcements, or user accounts are preloaded.

In PowerShell, from the repository root:

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

In `backend/.env`, change `DATABASE_URL` to the **direct, unpooled Neon URL** and set a local-only JWT secret. Example structure:

```dotenv
APP_ENV=development
DATABASE_URL=postgresql://DB_USER:DB_PASSWORD@YOUR-DIRECT-ENDPOINT.ap-southeast-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require
JWT_SECRET=local-bootstrap-secret-change-this-value
TOKEN_EXPIRY_MINUTES=720
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
SEED_DEMO=false
```

Replace the URL placeholders with your exact direct URL. Do not include angle brackets. Do not use the pooled host for schema initialization.

Initialise tables (this does not create any records):

```powershell
python -m app.cli init-db
```

Create the first Core account:

```powershell
python -m app.cli create-core --name "Sports Core" --email "YOUR-ADMIN-EMAIL"
```

The CLI prompts for the password twice. Use a unique password of at least 12 characters. Do not supply the password as a command-line argument, because shell history can retain it.

**Verify the database is empty except for its schema and the Core account.** The house list is a built-in validation list, not database rows.

### If you are reusing an older development database

The safer option is to create a new Neon project. If you intentionally need to wipe a previous database, first check that it contains nothing you need. With `backend/.env` pointing to that database's direct URL, run:

```powershell
python -m app.cli clear-data
```

Type the exact confirmation `CLEAR ALL SPORTS DATA` when prompted. This irreversibly deletes all user accounts, events, fixtures, results, performance entries, announcements, custom sections, assignments and audit records. It retains the database schema. Afterwards run `python -m app.cli init-db` and `python -m app.cli create-core ...` again. Do not run this on a database containing real information you want to keep.

## 4. Deploy the FastAPI backend to Vercel

The backend includes `pyproject.toml` with `tool.vercel.entrypoint = "app.main:app"`. Runtime secret/database/CORS validation is performed by request middleware, not during module import. This is intentional: Vercel imports the FastAPI object during build-time discovery, when deployment environment variables may not yet be available. The API fails closed with HTTP 503 if production configuration is missing at request time.

### Troubleshooting `FASTAPI_ENTRYPOINT_NOT_FOUND`

If Vercel reports `Found app/main.py but it does not define a top-level "app" FastAPI instance`, check the Function logs and the source version being deployed. In this repository, `app/main.py` already exports `app = FastAPI(...)`. The earlier failure was caused by production environment validation running during module import: Vercel imports the module while discovering/building the function, before some environment variables may be injected. That raised a `RuntimeError` before Python reached the `app = FastAPI(...)` assignment, and Vercel surfaced it as an entrypoint-not-found error.

This release fixes that sequence. Production settings are now checked by middleware before an API request is handled, and the check returns HTTP 503 when configuration is missing or unsafe. `pyproject.toml` also explicitly declares `app.main:app` as Vercel's entrypoint. After pulling this fix:

1. Confirm the backend Vercel project's Root Directory is `backend`.
2. Confirm `backend/pyproject.toml` contains `[tool.vercel]` and `entrypoint = "app.main:app"`.
3. Configure `APP_ENV`, `DATABASE_URL`, `JWT_SECRET`, `CORS_ORIGINS`, and `SEED_DEMO=false` in the backend project's **Production** Environment Variables.
4. Commit and push the fix to the connected GitHub branch, or trigger a fresh deployment after the commit is available. Do not promote the failed build.
5. Test `/api/health`. If it returns HTTP 503, inspect the Function logs and correct the missing/invalid production environment variable; the entrypoint has loaded, but runtime configuration is not yet valid.


1. Sign in at [Vercel](https://vercel.com/).
2. Select **Add New → Project** and import the GitHub repository.
3. Name the project `sports-at-paradox-api`.
4. Set **Root Directory** to `backend` (not the repository root).
5. Enable the option to include files outside the root only if Vercel explicitly requires it; this backend is self-contained under `backend/`.
6. Let Vercel detect the Python/FastAPI app. Do not set a Node build command, static output directory, or frontend framework preset for this project. FastAPI is detected from `requirements.txt`; the exported ASGI object is `app` in `app/main.py`.
7. The included `backend/.python-version` selects Python 3.12. The included `backend/vercel.json` sets the Function region to Singapore (`sin1`).
8. Before deploying, add the environment variables below in **Project → Settings → Environment Variables**. Choose the **Production** environment (and Preview too only if you want preview deployments to use the production database; normally do not).

| Variable | Value |
|---|---|
| `APP_ENV` | `production` |
| `DATABASE_URL` | Full **pooled** Neon connection URL (hostname includes `-pooler`) |
| `JWT_SECRET` | A unique random secret of at least 32 characters |
| `TOKEN_EXPIRY_MINUTES` | `720` |
| `CORS_ORIGINS` | Exact frontend production origin, e.g. `https://sports-at-paradox-frontend.vercel.app` |
| `SEED_DEMO` | `false` |

Generate a strong JWT secret locally (run in PowerShell; Python is installed):

```powershell
py -3.12 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the generated value into Vercel's `JWT_SECRET` field. Do not commit it. The `CORS_ORIGINS` value must be an origin only: `https://...`, with no `/api`, path, or trailing slash. If you later add a custom domain, add its exact HTTPS origin as a comma-separated value.

9. Deploy the backend project. Copy its production domain, for example `https://sports-at-paradox-api.vercel.app`.
10. Verify:

```text
https://YOUR-BACKEND-PROJECT.vercel.app/api/health
```

Expected JSON:

```json
{"status":"ok","database":"ok","service":"sports-at-paradox-2027"}
```

If it returns a database error, check the Vercel Function logs and confirm that `DATABASE_URL` is the full pooled Neon URL with SSL parameters.

## 5. Deploy the React/Vite frontend to Vercel

1. In Vercel, select **Add New → Project** and import the same GitHub repository again. This is a separate project, not a duplicate folder deployment under the API project.
2. Name it `sports-at-paradox-frontend`.
3. Set **Root Directory** to `frontend`.
4. Framework preset: **Vite**.
5. The included `frontend/vercel.json` already sets:
   - Install command: `npm install --no-audit --no-fund`
   - Build command: `npm run build`
   - Output directory: `dist`
   - SPA rewrite to `index.html` and security/cache headers.
6. Add the environment variable:

| Variable | Value |
|---|---|
| `VITE_API_BASE_URL` | `https://YOUR-BACKEND-PROJECT.vercel.app/api` |

7. Deploy the frontend. Copy the production domain, e.g. `https://sports-at-paradox-frontend.vercel.app`.
8. Return to the backend Vercel project and set `CORS_ORIGINS` to that exact frontend origin (no trailing slash), then redeploy the backend.
9. Redeploy the frontend once more if you changed `VITE_API_BASE_URL` after its initial deployment.

The frontend environment variable is compiled into the Vite bundle. Changes require a new frontend deployment.

## 6. Optional: deploy both projects using the Vercel CLI

Use the Git-connected Vercel projects above for the first release; Vercel then deploys on each push to `main`. If you prefer commands, install the CLI:

```powershell
npm install --global vercel
vercel login
```

Link and deploy the frontend project from its own root:

```powershell
cd frontend
vercel link
vercel --prod
```

Choose the existing `sports-at-paradox-frontend` project during linking.

Link and deploy the backend project separately:

```powershell
cd ..\backend
vercel link
vercel --prod
```

Choose the existing `sports-at-paradox-api` project during linking. Environment variables must already be configured in Vercel. The CLI will use the corresponding project linkage stored in each folder's `.vercel/` directory; `.vercel/` is ignored by Git.

## 7. First login and populate the application

1. Open the frontend production URL.
2. Open the management/login link.
3. Sign in using the Core email and password created in step 3.
4. Create the first event yourself. Choose its category, type/name and either **Inter-house** or **Open competition**.
5. Assign its Event Head and Event Deputy Head; then add Event Volunteers.
6. Configure the page modules and custom sections.
7. Add fixtures, locations, schedule and event announcements.
8. For Inter-house competitions, choose from the built-in 12-house list. The backend validates house spellings and prevents the same house appearing on both sides of an inter-house fixture.
9. Submit, approve and publish official results. Only published results are visible publicly.
10. Publish the event only after reviewing its public page.

There are no default sports to remove: the public page starts empty until you create and publish events.

## 8. Production verification checklist

- [ ] GitHub Actions passes both backend tests and frontend build.
- [ ] Backend Vercel deployment is successful in `sin1`.
- [ ] Neon database region is Singapore (`aws-ap-southeast-1`).
- [ ] `GET /api/health` returns `status: ok` and `database: ok`.
- [ ] Frontend Vercel deployment is successful.
- [ ] `VITE_API_BASE_URL` points to the backend `/api` URL.
- [ ] Backend `CORS_ORIGINS` exactly matches the frontend production origin.
- [ ] Public home page has no competitions until the team creates and publishes one.
- [ ] No demo accounts, fixtures, results or announcements exist in the database.
- [ ] Core login works and a password change succeeds.
- [ ] Event Head / Deputy / Volunteer permissions have been tested separately.
- [ ] Inter-house event fixture and performance forms offer all 12 houses.
- [ ] Open event forms do not require a house.
- [ ] Results remain private until approved and published.
- [ ] Public routes load directly on mobile and desktop.
- [ ] PWA installation and the Paradox app icon are checked on Android and iOS.
- [ ] Neon backup/restore process and Vercel usage alerts are configured.
- [ ] A rehearsal with the real event team has been completed before sharing the URL widely.

## 9. Secure the login endpoint with Vercel Firewall

The API validates credentials and issues signed sessions, but the application does not currently maintain a distributed login-attempt counter. Add a Vercel WAF rate-limit rule to the **backend Vercel project** before inviting the full team:

1. Open the `sports-at-paradox-api` project in Vercel.
2. Open **Firewall** and choose **Configure → New Rule**.
3. Add conditions: **Request Path** equals `/api/auth/login` AND **Request Method** equals `POST`.
4. Choose **Rate Limit**, Fixed Window, `60 seconds`, `10 requests`, keyed by source IP.
5. Set the action to **Too Many Requests (429)**.
6. Save, review and publish the rule. Start with the rule in Log mode if you want to inspect matching traffic before enforcing it.

Vercel documents WAF rate limiting as available on all plans, but its usage-based rate-limiting charges are separate from the plan fee. Review the pricing dialog shown in the dashboard before publishing. Counters are per region; this API is pinned to Singapore (`sin1`). See [Vercel WAF rate limiting](https://vercel.com/docs/vercel-firewall/vercel-waf/rate-limiting) and [WAF usage and pricing](https://vercel.com/docs/vercel-firewall/vercel-waf/usage-and-pricing).

## 10. Neon plan choice for rehearsals and event day

Neon's Free plan currently includes 100 compute-unit hours per project per month, 1 GB of database storage per project, and 5 GB of public network transfer. Free compute suspends after five minutes of inactivity and that scale-to-zero behaviour cannot be disabled. The first database request after an idle period may therefore be slower while compute wakes up. This is acceptable for development and early rehearsals, but test it with your actual traffic pattern before relying on it for a live match-day experience.

Neon Launch is usage-based and lets you disable scale-to-zero. Consider it for the event period if you need the database to remain awake during match operations. Set spending alerts and monitor compute, storage and egress. Current plan limits and rates are documented at [Neon plans](https://neon.com/docs/introduction/plans).

## 11. Vercel plan eligibility

Vercel's current Terms state that the Hobby plan is for personal or non-commercial use. This is an official institutional festival application, so confirm with the institution and Vercel that the intended use qualifies before relying on Hobby. If it does not, use a plan that permits the deployment. Check [Vercel Terms of Service](https://vercel.com/legal/terms) and current [Vercel pricing](https://vercel.com/pricing).

## 12. Platform notes and limits

- Vercel runs FastAPI as a serverless Function. Do not rely on in-process background workers, scheduled loops, or local filesystem persistence. The current platform uses request/response APIs and Neon for persistent records.
- Use the Neon pooled URL for the deployed API. Neon documents pooled connections as the default choice for web/serverless workloads; use direct connections for schema initialization, migrations, and similar administrative tasks.
- The API and database are in Singapore to minimise their round-trip latency. Vercel serves frontend static assets through its global CDN.
- The current release does not include an email invitation/password-reset service, persistent media upload storage, or live WebSocket score streaming. Create and manage staff accounts through the Core management interface; host any event banners at stable HTTPS image URLs until a persistent object-storage service is added.
- Advanced sport-specific tie-break calculations must be checked against the final rules before the official competition tables are relied on.
- No image/object storage service is included. Event banners and custom images currently use external HTTPS image URLs. Avoid uploading sensitive/private files to untrusted image hosts.
- Sport-specific scoring rules must be configured and verified for each competition before relying on automated tables. Generic W/D/L standings are not a replacement for cricket NRR, goal difference, volleyball set difference, or chess tie-break rules.
- There is no email invitation/password-reset workflow in the current release; Core creates staff accounts and shares credentials securely.
- Confirm that your Vercel account's plan terms fit this official event use. The free Hobby plan is restricted to personal or non-commercial use; Vercel's terms and plan details can change.
- Check Neon usage and billing limits before event day. For a public tournament day, avoid a database tier that could pause or suspend compute unexpectedly.


## Backend Vercel dependency installation (important)

The backend Vercel project must have its **Root Directory set to `backend`**. The backend root contains both `requirements.txt` and `pyproject.toml`; both declare the pinned runtime dependencies. Do not set the backend project's Install Command to `npm install`, and do not set a custom Build Command that bypasses the Python framework build. Leave Build and Install commands at their Vercel defaults.

The `pyproject.toml` explicitly declares FastAPI and the other runtime packages, selects `app.main:app`, and runs `verify_vercel_deps.py` after dependency installation. This build check imports FastAPI, SQLAlchemy, Psycopg and the app entrypoint. If Vercel fails to install Python packages, deployment now fails during the build with a clear import error instead of deploying a function that later returns `FUNCTION_INVOCATION_FAILED`.

When checking the Vercel backend Build Logs, confirm that the build is operating from the `backend` project root and that Python dependencies are being installed from the backend dependency manifest. If the log contains no Python dependency-install step, open Project Settings → Build and Deployment and correct Root Directory to `backend`; also remove any custom Node.js Install Command. Confirm that `backend/requirements.txt`, `backend/pyproject.toml`, `backend/.python-version`, and `backend/verify_vercel_deps.py` are committed to GitHub.


## Fix for `ModuleNotFoundError: No module named fastapi` on Vercel

The backend now declares its pinned runtime dependencies in **both** `requirements.txt` and the standard `[project].dependencies` section of `pyproject.toml`. Vercel's Python runtime detects the framework from either dependency manifest. The build also runs `verify_vercel_deps.py` after dependency installation; it imports FastAPI, SQLAlchemy, Psycopg and the `app.main:app` entrypoint. A missing package should now fail the deployment build rather than first appearing as a runtime HTTP 500.

For the separate backend Vercel project, open **Settings → Build and Deployment** and verify the following exactly:

- **Root Directory:** `backend` (not the repository root and not `backend/app`).
- **Framework Preset:** FastAPI if offered by the dashboard; otherwise leave framework detection on automatic/Other as supported by the project UI.
- **Install Command:** leave the Vercel default. Remove overrides such as `npm install`.
- **Build Command:** leave the Vercel default. Remove custom commands that bypass the Python runtime build.
- **Output Directory:** leave unset/default.
- Confirm `requirements.txt`, `pyproject.toml`, `.python-version`, `vercel.json`, and `verify_vercel_deps.py` are present inside the backend project root in the GitHub commit.

After changing settings, redeploy without using the previous build cache for the first diagnostic deployment. In the build log, look for Python dependency installation and the `[vercel-build-check]` lines. If the build fails at `verify_vercel_deps.py`, the error now identifies the exact missing package. If the runtime still reports `No module named fastapi`, the backend Vercel project is almost certainly pointed at the wrong Root Directory or an Install/Build override is preventing Python dependency discovery.

### Apply the structured event-page content schema update

From the backend directory, with the production Neon `DATABASE_URL` configured in the environment, run:

```bash
python -m app.cli init-db
```

This creates the `event_page_content` table if it does not exist. It does not clear or rewrite existing events, fixtures, results, users, or announcements. Deploy the updated frontend and API only after this schema command succeeds.


## Student Hub foundation upgrade

For an existing deployment, do not run `clear-data` and do not recreate the Neon database.

### 1. Update the source

Extract the updated ZIP and push the complete repository to the existing GitHub repository. Keep the `frontend` and `backend` project root directories unchanged in Vercel.

### 2. Apply the safe schema initialisation

From PowerShell at the repository root:

```powershell
cd backend
.venv\\Scripts\\Activate.ps1
python -m app.cli init-db
```

This initialisation is additive and includes normalisation of legacy `Pichavram` house values to `Pichavaram`. Take a Neon backup/restore point before running it in production. Do not run `clear-data`.

### 3. Install and build the frontend

```powershell
cd ..\\frontend
npm install
npm run build
```

This repository does not include a generated `package-lock.json`; use `npm install` rather than `npm ci` unless you intentionally generate and commit a lockfile as part of dependency governance.

### 4. Deploy

Commit and push the updated source:

```powershell
cd ..
git add .
git commit -m "Add Student Hub search, offline support and calendar exports"
git push origin main
```

Vercel should deploy both projects from the same repository. Confirm the frontend's `VITE_API_BASE_URL` points to the production API and the API's CORS allowlist includes the production frontend origin.

### 5. Smoke-test the release

- Open the public homepage and search for an event, house, venue and participant.
- Filter announcements by All, Urgent and General.
- Open a scheduled match and download its `.ics` calendar file.
- Load the homepage once while online, then test the cached public shell and public data with the network disabled.
- Confirm the offline warning is visible and that old cached data is not presented as current.
- Confirm login, result submission, approval and publishing still work online.
- Verify Pichavaram is shown in public and admin house selectors.

## Release boundary

This package is a foundation increment. It does not yet include server-side Web Push, student accounts, cloud-synchronised subscriptions, a full operations task manager, bulk fixture editing, or distributed Redis event fan-out. Those are documented in `docs/PRODUCT-ROADMAP-AND-RELEASE.md` and require further implementation and production infrastructure.
