# Sports at Paradox 2027

An independent sports information and event administration platform for Paradox 2027. Participants use the public portal without logging in. Department and event-team members use the authenticated management portal.

## Launch baseline: intentionally empty

The application starts with **no events, sports, fixtures, scores, announcements, demo users, or demo accounts**. The Sports Department enters all competitions and staff accounts after deployment.

The following 12 house names are built in as selectable values for Inter-house competitions only:

1. Sundarbans
2. Saranda
3. Nilgiri
4. Nallamala
5. Pichavaram
6. Bandipur
7. Wayanad
8. Namdapha
9. Gir
10. Kaziranga
11. Corbett
12. Kanha

House names are not events or seeded records. For Open competitions, house affiliation is not required.

## Technology

- Frontend: React, TypeScript, Vite
- Backend: Python 3.12, FastAPI, SQLAlchemy, Psycopg 3
- Database: Neon PostgreSQL
- Hosting: Vercel for both frontend and FastAPI backend
- Installability: Progressive Web App (PWA)

The repository is deployed as **two Vercel projects from the same GitHub repository**:

- `frontend/` is the Vite static frontend.
- `backend/` is the FastAPI Python Function.

There is no Render service, Docker deployment, Firebase dependency, or other hosting service in this setup.

## Source layout

- `frontend/src/features/` contains user workflows grouped by product area.
- `frontend/src/lib/` contains shared API, media and domain types.
- `frontend/src/admin-layout.css` defines shared admin spacing, card alignment and responsive breakpoints; the earlier stylesheets provide base and brand rules.
- `backend/app/main.py` defines the HTTP API; `backend/app/content_schema.py` owns validation for public event page content.
- `backend/app/models.py` defines persisted entities, and `backend/app/schema.py` applies numbered database migrations.
- `docs/` contains operational and deployment guidance. Unimported visual experiments are not shipped with the frontend.

## Local setup (Windows PowerShell)

Open two PowerShell terminals from the repository root.

### 1. Backend

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

For local SQLite development, the example `.env` is ready to use. Keep `SEED_DEMO=false`. Initialise the empty database:

```powershell
python -m app.cli init-db
```

Start the API:

```powershell
uvicorn app.main:app --reload --port 8000
```

Local API health check: `http://localhost:8000/api/health`.

### 2. Frontend

In the second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the URL printed by Vite, normally `http://localhost:5173`.

The frontend uses the same host on port `8000` by default during local development. To point it elsewhere, set `VITE_API_BASE_URL` in `frontend/.env.local` to the API base URL including `/api`.

## First Core account

A production database starts empty. There is no default login and no password embedded in the repository. After the Neon database is created and the backend `.env` points at its **direct, unpooled** connection string, initialise its schema and create the first Core account:

```powershell
cd backend
.venv\Scripts\Activate.ps1
python -m app.cli init-db
python -m app.cli create-core --name "Sports Core" --email "YOUR-ADMIN-EMAIL"
```

The command prompts for a password and confirmation. Use a unique password of at least 12 characters. The initial Core account can then create department users, event teams and competitions from the management portal.

## Removing records from an existing database

If you are connecting to a database used by an earlier development build, it may already contain old sample records. **The recommended route is to create a new, empty Neon project/database.**

If you deliberately want to wipe an existing database, configure `backend/.env` with that database's direct connection string and run:

```powershell
python -m app.cli clear-data
```

The command requires you to type `CLEAR ALL SPORTS DATA`. It permanently deletes every user, event, fixture, result, performance entry, announcement, custom section, assignment and audit record. It preserves the schema and the built-in 12-house list. Recreate the Core account afterwards. Do not run this against a database containing data you need.

## Deployment

Follow [`DEPLOYMENT-GUIDE.md`](DEPLOYMENT-GUIDE.md) for the full Vercel + Neon instructions, including separate Vercel project root directories, environment variables, database bootstrap, Core-account creation, CORS, CLI deployment and production verification.

## Useful commands

Backend tests:

```powershell
cd backend
pip install -r requirements-dev.txt
python -m pytest -q
```

Frontend production build:

```powershell
cd frontend
npm install
npm run build
```

## Important production notes

- Never commit `.env`, `.env.local`, database URLs, JWT secrets, or passwords.
- Use a Neon **pooled** connection string for the Vercel-hosted FastAPI application. Use a **direct** connection string for the one-time schema bootstrap and administrative database commands.
- Create events as drafts, configure page sections, add event staff, then publish when ready.
- Create rulebook, category, route, venue, gallery and participant content as hidden drafts. Review each entry, then show it on the public page. Published entries must be hidden before their content can be edited.
- No preselected sport names or event fixtures are shipped in the production database.
- The 12 houses are validated server-side for Inter-house fixture and performance entries.
- Results are not public until approved and published.
- Sport-specific tie-breaks and advanced scoring must be configured and tested against the department's final rules before relying on standings.
- Vercel Functions are serverless. Do not add in-process background workers or assume local files persist between invocations.
- Configure a Vercel Firewall rate-limit rule for `POST /api/auth/login` before inviting the full team; see the deployment guide.
- Neon Free currently scales to zero after five idle minutes. Test wake-up behaviour during rehearsals and consider usage-based Launch with scale-to-zero disabled for the live event window.
- Confirm Vercel plan eligibility: its current Hobby terms limit use to personal or non-commercial projects.
- Test the production deployment with the event team before distributing the public URL.


### Vercel backend dependency detection

For the separate backend Vercel project, set Root Directory to `backend`. Keep the default Install and Build commands. Both `requirements.txt` and `pyproject.toml` declare Python runtime dependencies. The Vercel build runs `verify_vercel_deps.py` after installation and fails immediately if `fastapi` or another required import is missing. See `DEPLOYMENT-GUIDE.md` for troubleshooting.


### Vercel Python dependency build check

The backend declares the same pinned dependencies in `requirements.txt` and `pyproject.toml`. Vercel runs `verify_vercel_deps.py` after dependency installation to ensure required modules and `app.main:app` are importable. For the backend Vercel project, set Root Directory to `backend` and leave custom Install/Build Command overrides unset. See `DEPLOYMENT-GUIDE.md` if you see `ModuleNotFoundError: No module named fastapi`.


## Reliability and tournament operations

The platform includes a durable SSE change feed for public refresh signals, an operational command-centre API and dashboard, round-robin and single-elimination fixture generation, knockout winner advancement, paginated fixture retrieval, and idempotency protection for result submission. See [`docs/TOURNAMENT-OPERATIONS-UPGRADE.md`](docs/TOURNAMENT-OPERATIONS-UPGRADE.md) for endpoint details and production caveats.

**Capacity note:** this is not a certification for thousands of simultaneous viewers. The current SSE feed polls the durable outbox from Vercel function instances. Before the live tournament, move fan-out to a managed pub/sub/realtime service and run concurrency, soak, reconnect, database-pool and failure-injection tests against the production deployment.
