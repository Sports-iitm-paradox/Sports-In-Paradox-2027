# Go-live guide — Sports at Paradox 2027

This repository is prepared for a split deployment:

- **Frontend:** Vercel static Vite deployment (`frontend/`).
- **API:** Render Docker web service (`backend/`, FastAPI/Uvicorn).
- **Database:** Neon managed PostgreSQL in Singapore.

This keeps the public site on a CDN, runs the Python API as a persistent web service, and stores tournament data in PostgreSQL. The app's production configuration rejects SQLite, demo seeding, weak JWT secrets and wildcard/non-HTTPS CORS origins.

> This guide prepares the repository for deployment. It does not deploy the project into your accounts. The API and website are only live after you connect the Git repository, create the hosting resources, set the environment variables and complete the smoke tests below.

## Recommended launch stack and indicative cost

For this existing React/Vite + FastAPI + SQLAlchemy application, use **Vercel + Render + Neon PostgreSQL**. It preserves the current code and requires the fewest changes.

| Layer | Recommendation | Current published starting point |
|---|---|---|
| Frontend | Vercel Pro for an official organisation/event deployment | USD $20/month, plus any usage beyond the included credit and applicable taxes |
| API | Render Docker web service, `1c-2g` (1 CPU / 2 GB) in Singapore | USD $25/month for the service compute |
| Database | Neon Launch in Singapore, pooled endpoint | Usage-based: USD $0.106 per CU-hour and USD $0.35 per GB-month of storage, plus any applicable usage |

A practical starting budget is **about USD $45/month plus Neon usage, tax and any extra hosting workspace/usage charges**. Render's Pro workspace, if required for team collaboration, is separately listed at USD $25/month plus service compute. Prices can change; confirm the provider dashboard before purchase. These are not load-tested capacity guarantees.

Vercel's free Hobby plan is for personal or non-commercial use. Since this is an official institutional event platform, obtain approval that Hobby is permitted or use Pro. The Render `1c-2g` service is a non-sleeping starting size. Neon Free is useful for rehearsal, but it is not a good event-day default because its compute suspends after five minutes of inactivity; Neon Launch lets you disable scale-to-zero during the competition window. Re-enable it after the event if you want to reduce idle compute costs.

## 0. Before creating cloud resources

1. Extract the repository and open the project root (the folder containing `render.yaml`, `frontend/` and `backend/`).
2. Keep the supplied `frontend/vercel.json`, `render.yaml`, `backend/Dockerfile` and `.github/workflows/ci.yml` in place.
3. Do not commit `.env`, `.venv`, `node_modules`, SQLite databases, access tokens, database URLs or passwords.
4. Do not use the development demo accounts or demo database in production.
5. Decide the official production hostname before configuring CORS. For example, this might be the Vercel production domain or an approved Paradox/IIT domain.

## 1. Create the GitHub repository

Create a private GitHub repository for the source, for example `sports-at-paradox-2027`.

From PowerShell, open the project root and run:

```powershell
git init
git add .
git commit -m "Prepare Sports at Paradox 2027 for production"
git branch -M main
git remote add origin https://github.com/YOUR-ORG/sports-at-paradox-2027.git
git push -u origin main
```

Replace `YOUR-ORG` with the GitHub organisation or account that owns the repository. If the project is already a Git repository with a remote, do not run `git init` or add another remote; just commit and push the changes.

The included GitHub Actions workflow runs the backend tests and the frontend production build on pushes and pull requests to `main`. Wait for both checks to pass before deploying.

## 2. Create the production PostgreSQL database on Neon

1. Create a Neon account and a new project named `sports-at-paradox-prod`.
2. Select **Singapore** (`aws-ap-southeast-1`) as the region. Keep the API and database in the same region where possible to reduce network latency.
3. Create/use the production branch and database. Do not use a development database that contains demo records.
4. In Neon, open **Connect**, enable **Connection pooling**, and copy the pooled connection string. It normally contains `-pooler` in the hostname and includes SSL parameters. Copy the complete string exactly from the Console; do not construct the hostname yourself.
5. Keep the database password private. Never paste it into source code, a GitHub commit, a screenshot or a public message.

The backend accepts the standard `postgresql://` URL from Neon and normalizes it to the Psycopg 3 SQLAlchemy driver. The connection-pooler compatibility setting is already applied in `backend/app/database.py`.

The Free database tier is appropriate for development and a deployment rehearsal. For the live event, use Neon Launch and review compute, storage, transfer and restore-history settings. The Free compute suspends after five minutes idle. Launch also scales to zero by default, but you can disable scale-to-zero during the event window to avoid a wake-up delay; that compute remains billable while running. Re-enable scale-to-zero after the event if desired. Keep an eye on Neon spend notifications and usage.

## 3. Deploy the FastAPI backend on Render

The root `render.yaml` is a Render Blueprint. It configures a Docker web service in Singapore using the backend Dockerfile and a `1c-2g` starting compute plan.

1. Create a Render account and connect the GitHub account that owns the repository.
2. From the Render Dashboard choose **New → Blueprint**.
3. Select the `sports-at-paradox-2027` repository and the `main` branch. Render should detect the root `render.yaml` and show the service `sports-at-paradox-api`.
4. Review the service before applying the Blueprint. Confirm the region is Singapore and the plan is `1c-2g` (1 CPU / 2 GB RAM). The current published Render compute price for that plan is USD $25/month, excluding applicable taxes and any workspace/other usage. The smaller `0.5c-512mb` plan is currently USD $7/month, but use it for a test or light staging instance rather than assuming it will handle peak tournament traffic.
5. Apply the Blueprint. Render creates the service and prompts for the environment variables marked `sync: false`.
6. Set these values in the Render service's **Environment** settings:

| Variable | Value |
|---|---|
| `APP_ENV` | `production` |
| `DATABASE_URL` | The complete Neon **pooled** PostgreSQL connection string copied in Step 2 |
| `JWT_SECRET` | Keep the strong secret generated by the Blueprint. Do not replace it with a short or reused password. |
| `CORS_ORIGINS` | The exact frontend production origin(s), comma-separated, e.g. `https://sports-at-paradox-2027.vercel.app` |
| `TOKEN_EXPIRY_MINUTES` | `720` (12 hours) unless the department chooses a shorter session |
| `SEED_DEMO` | `false` |

`CORS_ORIGINS` must contain only exact HTTPS origins, without a path or `/api`. Do not use `*`. Add the final custom domain as another origin only after it has been configured. Vercel Preview URLs have different origins; do not open production CORS to every preview hostname. Use the production domain for launch validation.

7. Save changes and deploy. Render builds the container from `backend/Dockerfile` and starts Uvicorn on the injected `PORT`.
8. Copy the Render service URL, such as `https://sports-at-paradox-api.onrender.com`.
9. Open `https://YOUR-API-HOST.onrender.com/api/health`. It must return HTTP 200 with `status: ok` and `database: ok`. If it returns 503, check the Neon URL and Render logs. If the deployment fails at startup, check all required production variables first.

The production API intentionally disables the interactive Swagger/OpenAPI documentation routes. `/api/health` remains available for the hosting health check.

### Create the first Core account

The production database is intentionally empty because `SEED_DEMO=false`. After the API has started successfully, open the Render service's **Shell** and run:

```bash
python -m app.cli create-core --name "Sports Core" --email "YOUR-ADMIN-EMAIL"
```

The command asks for the password interactively and asks you to confirm it. Use a unique password with at least 12 characters. Do not put a production password in a shell command or source file. The bootstrap command refuses to create a second initial Core account. After signing in, Core can create the remaining department accounts and appoint event teams from the management portal.

## 4. Deploy the Vite frontend on Vercel

1. Create a Vercel account and connect the same GitHub repository.
2. Choose **Add New → Project** and import `sports-at-paradox-2027`.
3. Set **Root Directory** to `frontend` (not the repository root).
4. Confirm the Vite project settings:
   - Framework preset: **Vite**
   - Install command: `npm install --no-audit --no-fund`
   - Build command: `npm run build`
   - Output directory: `dist`
   - Node.js: **22.x** (22.12 or later)
5. Add the Vercel Production environment variable:

   | Variable | Value |
   |---|---|
   | `VITE_API_BASE_URL` | `https://YOUR-API-HOST.onrender.com/api` |

   Use the actual Render service URL and include `/api` at the end. Do not add a trailing slash. `VITE_` variables are embedded into the frontend during the build, so redeploy after changing this value.

6. Deploy. The `frontend/vercel.json` file contains the SPA rewrite so direct URLs such as `/events/cricket` and `/matches/123` resolve to the React application, plus cache rules for the service worker and assets.
7. Copy the production Vercel domain, for example `https://sports-at-paradox-2027.vercel.app`.
8. Go back to Render → Environment and set `CORS_ORIGINS` to that exact domain (and any approved custom frontend domain, comma-separated). Save and redeploy the API.
9. Reload the Vercel site and verify public data and management login. If the browser reports a CORS error, compare the browser's exact `Origin` with `CORS_ORIGINS` in Render. Include scheme and hostname, but no path.

### Vercel plan note

Vercel's Hobby plan is specified for personal or non-commercial use. Because this is an official institutional/event platform, confirm that the intended deployment qualifies under Vercel's current terms. If it does not, use a Pro/team plan or host the static frontend on another provider. The Vite build itself remains a static SPA and does not require Vercel server functions.

## 5. Firebase: will it work?

Yes, but it is not the simplest fit for this codebase.

- **Firebase Hosting** can serve the Vite frontend as a static single-page application.
- **Cloud Run** can run the existing Python/FastAPI Docker container and Firebase Hosting can route API paths to it.
- The existing backend is built around SQLAlchemy models and PostgreSQL. Replacing PostgreSQL with **Cloud Firestore** would be a separate data-layer rewrite because Firestore is a document/NoSQL database, not a drop-in PostgreSQL replacement.

If your team wants a Google Cloud-only stack, use Firebase Hosting + Cloud Run + PostgreSQL (for example Cloud SQL for PostgreSQL). Do not switch this application to Firestore just to use Firebase Hosting. For this repository, Vercel + Render + Neon is fewer moving parts and keeps the backend/database technology already implemented.

## 6. Domain and installable app

- Keep the Vercel-provided HTTPS domain for initial validation.
- If an official Paradox/IIT domain is available, add it in Vercel's Domains page and complete the DNS records it provides. Add the final `https://` origin to Render `CORS_ORIGINS` and redeploy the API.
- Android: open the production site in Chrome and choose **Install app** / **Add to Home screen**.
- iPhone: open the production site in Safari, tap **Share**, then **Add to Home Screen**.
- The PWA shell may be available offline, but schedules, current scores and all management operations need an internet connection. Never treat an offline page as a live result feed.

## 7. Production smoke-test checklist

Do this with real accounts and real event data before announcing the URL.

### Infrastructure

- [ ] Render `/api/health` returns HTTP 200 and database `ok`.
- [ ] Vercel production deployment has a successful build log.
- [ ] Render and Neon are both in Singapore.
- [ ] `APP_ENV=production`, `SEED_DEMO=false`, strong `JWT_SECRET` and exact CORS origins are set.
- [ ] No `.env`, database file, test data or demo password is committed.

### Access control

- [ ] Public visitors can browse published events, fixtures, published scores and announcements without signing in.
- [ ] Admin routes reject unauthenticated requests.
- [ ] Core can create and assign department/event team members.
- [ ] Super Coordinators and Coordinators see only assigned events and permissions.
- [ ] Event Head/Deputy Head can manage only their assigned event.
- [ ] Event Volunteers cannot approve or publish their own submitted results.
- [ ] A user assigned to one event cannot access another event's management data.

### Tournament information

- [ ] Confirm each event's actual **Inter-house** or **Open** format.
- [ ] Confirm the official twelve-house spelling and use only approved fixtures.
- [ ] Enter a test fixture and confirm it appears in the public feed.
- [ ] Mark a test fixture Live and verify the public match centre updates.
- [ ] Submit, approve and publish a test result; verify the score is hidden before publication and visible afterwards.
- [ ] Confirm points-table configuration matches the approved sport rules. Do not use the basic W/D/L table where cricket NRR, set difference, chess tie-breaks or other custom scoring rules apply.
- [ ] Publish and unpublish a test event announcement and verify public visibility.

### Device and load checks

- [ ] Test Android Chrome and iPhone Safari, including Add to Home Screen.
- [ ] Test desktop, tablet and phone widths; check navigation, form submission, checkboxes, dropdowns, modals and tables.
- [ ] Test a weak mobile connection and a temporary API outage. Confirm the UI shows an error/stale-data warning instead of presenting old data as live.
- [ ] Run a controlled load test before the event against the actual hosting resources. Do not infer peak capacity from a successful developer test.
- [ ] Verify database backup/restore procedure and keep a copy of the final fixtures and results outside the hosting provider.

## 8. Important scope and launch limitations

The application is prepared for deployment, but the following are not represented as finished enterprise features:

- Match-centre live refresh is polling (not WebSockets). It refreshes at the intervals documented in the UI.
- The default points table supports configured win/draw points; sport-specific cricket net run rate, volleyball set difference, football goal difference and chess tie-break rules still need to be implemented/verified against final regulations before enabling those tables.
- Banner/custom image content currently uses image URLs rather than an integrated authenticated file-upload/storage service.
- Password reset and invite emails are not implemented; initial accounts and temporary passwords are managed by Core.
- A full production security review, dependency audit, concurrency/load test and recovery drill must be completed before event-day use.
- The current API does not have a shared/distributed login rate limiter. Before public launch, add an edge/WAF rate limit for `/api/auth/login` (or a shared rate-limit store) and keep the API at one instance until that protection is in place. Do not rely on browser-side throttling for account security.
- Management access currently uses bearer tokens stored by the frontend. Use strong unique passwords, restrict account creation to authorised Core/Deputy Core users, and review accounts and access permissions before the event.

Treat the Vercel and GitHub Actions build results as the frontend release gate. The development environment used to prepare this package could not reach the npm registry consistently, so the full frontend build is not certified by this local session. The included GitHub Actions workflow and Vercel deployment will run the actual build in their build environments.
