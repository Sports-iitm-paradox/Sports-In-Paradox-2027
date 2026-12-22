# Sports at Paradox 2027

A standalone sports information and event administration platform for Paradox 2027. It is intentionally independent from Sports OMS.

## What is included

- Public sports portal. Participants can browse events, schedules, published results, event-wise standings and announcements without an account.
- Authenticated management portal for Sports Department and event teams.
- Department hierarchy: Core, Deputy Core, Super Coordinator, Coordinator and Volunteer.
- Event hierarchy: Event Head, Event Deputy Head and Event Volunteer.
- Event-scoped access and per-assignment permissions. One account can hold multiple assignments.
- Event page builder with platform modules and event-specific custom sections.
- Event creation from the admin portal, so future competitions can be added without changing application code.
- Fixture management, result submission, separate verification and publication stages.
- Separate athletics performance entry for race times, distances and measurable results, with ASC/DESC ranking direction and result approval.
- Public API deliberately hides submitted/unapproved result details.
- Public match centre with live, today, upcoming, yesterday and published-results filters, backed by a public fixture feed.
- Event announcements, audit history and seed data for the eight initial sports/competition pages.

## Technology

- Frontend: React, TypeScript, Vite, React Router and Lucide icons.
- Backend: FastAPI, SQLAlchemy 2 and Pydantic.
- Authentication: signed bearer tokens and PBKDF2 password hashes.
- Local database: SQLite by default. PostgreSQL is supported by setting `DATABASE_URL` to a PostgreSQL SQLAlchemy URL. The backend requirements install Psycopg 3.3.10 with its matching binary package, including a CPython 3.14 Windows x64 wheel.

## Run locally

You need Python 3.11+ and Node.js 20.19+ or 22.12+. The frontend pins `@types/node` to 22.20.8, which satisfies Vite 7.1.11’s optional peer dependency (`^20.19.0 || >=22.12.0`). The API fallback uses the current browser hostname on port 8000 so local development works from a phone over the same Wi-Fi network; production deployments should set `VITE_API_BASE_URL` explicitly when the API is on a separate host.

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\\Scripts\\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Windows: copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

The API is at `http://localhost:8000/api`. Interactive API documentation is at `http://localhost:8000/docs`.

The first run creates the SQLite database and seeds demo events and accounts because `SEED_DEMO=true` by default. For a fresh non-demo deployment, set `SEED_DEMO=false` and create the first Core account using the CLI after the API package is installed:

```bash
cd backend
python -m app.cli create-core --name "Sports Core" --email "your-admin@example.org"
```

The CLI securely prompts for the password and confirmation. Do not pass production passwords as command-line arguments.

### 2. Frontend

In a second terminal:

```bash
cd frontend
npm install
cp .env.example .env   # Windows: copy .env.example .env
npm run dev
```

Open `http://localhost:5173`.


### Windows / Python 3.14 dependency note

The PostgreSQL driver is pinned as `psycopg[binary]==3.3.10`. Keep the `psycopg` and `psycopg-binary` versions matched; install the project using `pip install -r requirements.txt` rather than manually pinning the binary package to an older release. The local default database is SQLite, but the driver is included so the same backend environment can also connect to PostgreSQL.

If an earlier install attempt failed, stay in the activated backend virtual environment and rerun:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Demo accounts

These are development-only accounts. Change passwords and rotate `JWT_SECRET` before any deployment.

| Designation | Email | Password |
|---|---|---|
| Core | `core@sports.paradox` | `ParadoxCore2027!` |
| Deputy Core | `deputy@sports.paradox` | `ParadoxDeputy2027!` |
| Super Coordinator | `super@sports.paradox` | `ParadoxSuper2027!` |
| Coordinator | `coordinator@sports.paradox` | `ParadoxCoord2027!` |
| Department Volunteer | `volunteer@sports.paradox` | `ParadoxVolunteer2027!` |
| Cricket Event Head | `cricket.head@sports.paradox` | `CricketHead2027!` |
| Cricket Event Deputy | `cricket.deputy@sports.paradox` | `CricketDeputy2027!` |
| Cricket Event Volunteer | `cricket.volunteer@sports.paradox` | `CricketVolunteer2027!` |

The Super Coordinator, Coordinator and Department Volunteer demo accounts are assigned to the Cricket event as examples. The three Cricket event-team accounts demonstrate the separate event hierarchy.

## Official houses and competition formats

The application includes the 12 official Paradox houses in this order: **Sundarbans, Saranda, Nilgiri, Nallamala, Pichavram, Bandipur, Wayanad, Namdapha, Gir, Kaziranga, Corbett and Kanha**.

Each event has a competition format:

- **Inter-house:** each fixture side must be affiliated with a different official house. A side can be a house team or named player/pair, so the participant name is stored separately from the official house affiliation. Fixture forms use house selectors for affiliations. The event-wise points table starts with all 12 houses, including houses that have not played yet, and calculates standings only from published results. Performance entries in an inter-house athletics event require a house affiliation and show the house in the category leaderboard. Athletics results are ranked by the configured performance measure; an overall house-points formula is not assumed until the department sets the position-to-points rules.
- **Open competition:** participants and teams can be entered by name without forcing them into house-versus-house fixtures. A house affiliation can still be selected for individual performance entries when relevant.

Core or an authorised event editor chooses the format when creating an event and can change it later. Before switching an event with existing fixtures to Inter-house, assign two different official house affiliations to each fixture. The displayed participant can remain a player name, pair name or team name; the house affiliation is stored separately. Fixture teams can edit those affiliations before switching the event format. The public match centre also supports a house-wise fixture filter.

The current demo seed marks Cricket, Football and Volleyball as Inter-house because their example event descriptions are house-wise. Other seeded events start as Open until the department confirms their actual format. These are demonstration defaults, not a statement of the final tournament draw.

## Initial event pages

Seed data creates Cricket, Football, Badminton, Volleyball, Basketball, Chess, Kampus Run and Athletics. These are starter pages with illustrative content, not confirmed tournament fixtures. Replace the sample content with approved Paradox information.

## Role and permission model

### Department hierarchy

- **Core:** unrestricted department and platform access.
- **Deputy Core:** unrestricted operational access.
- **Super Coordinator:** access to assigned events, including review/publish permissions where granted.
- **Coordinator:** access to assigned event operations and content functions.
- **Volunteer:** limited access to assigned work. The seeded department volunteer can submit results for the example Cricket event.

### Event hierarchy

- **Event Head:** manages the assigned event page, fixtures, announcements, result review and event volunteers.
- **Event Deputy Head:** same operational event permissions by default, excluding department-wide authority.
- **Event Volunteer:** can view assigned event management information and submit results. Cannot approve or publish their own result.

Access is checked against the user's event assignment and permission list on every protected API request. A user can hold multiple assignments. Event Heads and Deputies can add/remove Event Volunteers for their event; only Core/Deputy Core can create accounts or grant department-level roles and appoint Event Heads/Deputies.

### Result publication workflow

`Submitted → Approved → Published`

- A result entry is never made public merely because it was submitted.
- A different authorised reviewer must approve a non-root submitter's result.
- Publishing requires the result to be approved.
- Rejected results return to the event team for correction.

### Event-wise points tables

For team sports, the public points table is calculated from published results only. The default is 3 points for a win and 1 for a draw. Configure `scoring_config` per event to change `points_per_win` and `points_per_draw` in the Event Page editor. This first version uses winner/draw outcomes for the default table; sport-specific score validation, net run rate, set difference and advanced tie-breakers should be configured when each competition's final rules are confirmed. Athletics and race pages use a separate performance-entry workflow: the event team enters the participant, category and value (such as seconds or metres), chooses whether lower or higher is better, then submits it for verification and publication. Public leaderboard ranks are calculated separately within each category.

## Adding an event

1. Sign in as Core or Deputy Core.
2. On Overview, choose **Create event**.
3. Select Physical Sport, Athletics or Chess, enter the event name and sport/format.
4. Open the new event under Event page and configure its modules, public description and custom sections.
5. Create the relevant user accounts under Accounts & Roles.
6. Open the event's Event Team page and assign Event Head, Event Deputy Head and Event Volunteers.
7. Create fixtures, enter results and publish official announcements.
8. Publish the event page when its information is ready for participants.

## API overview

Public endpoints (no login):

- `GET /api/public/houses` (official house directory; no login)
- `GET /api/public/events`
- `GET /api/public/events/{slug}`
- `GET /api/public/fixtures` (public match-centre feed; unapproved result details are redacted)
- `GET /api/public/matches/{id}` (public match detail; only published score details are returned)
- `GET /api/public/announcements`

Authenticated endpoints include:

- `/api/auth/login`, `/api/auth/me`, `/api/auth/change-password`
- `/api/admin/overview`, `/api/admin/users`, `/api/admin/assignments`
- `/api/admin/events` and event page/section management
- `/api/admin/events/{id}/matches`, fixture editing and result workflow routes
- `/api/admin/events/{id}/performances`, athletics performance submission, approval and publication routes
- `/api/admin/events/{id}/announcements`
- `/api/admin/events/{id}/team`, `/api/admin/audit`

See `/docs` on the local/development API for the full schema; interactive API documentation is disabled in production.

## Deployment

The repository includes a Vercel configuration for the Vite frontend, a Render Blueprint and Dockerfile for the FastAPI backend, GitHub Actions checks, and environment examples. For the recommended Vercel + Render + Neon production deployment, follow [`DEPLOYMENT-GUIDE.md`](DEPLOYMENT-GUIDE.md) step by step. Do not deploy the development demo database or accounts.

## Docker Compose

```bash
# Set a secure JWT_SECRET in your shell or .env file first
docker compose up --build
```

The compose setup is intended for a local demonstration with persistent SQLite volume storage. For production, use managed PostgreSQL and deploy the frontend and API with the environment settings above.

## Tests

```bash
cd backend
python -m pytest -q
```

The included backend tests cover public unauthenticated access, event scoping, result privacy before publication, separate review and publish stages, athletics ranking, password changes, dashboard activity isolation, hierarchy restrictions, live fixture status updates, official house validation and inter-house fixture affiliation workflows. The test database is recreated at the start of each test run.

## Current scope and known follow-on work

This is a functional foundation for the initial release, not a fully certified production deployment. Before live tournament use, configure an edge/WAF or shared-store rate limit for `/api/auth/login`, complete a security review and load test, and verify database backup/restore. Sport-specific scoring validations and tie-breakers (cricket net run rate, volleyball set difference, football goal difference, chess tie-breaks and athletics house-points rules), participant notification subscriptions, CSV imports for fixtures/participants, authenticated image uploads, password reset/invite emails, and richer chess pairing/athletics timing imports are follow-on work. The first version accepts banner image URLs. The current points table is for simple win/draw/loss competitions and must not be used as the scoring engine for races or sports requiring complex tie-break rules.

## Interface design (dark match-centre edition)

The current interface follows the supplied dark sports-score app reference. It uses a near-black application canvas (`#08090D`), graphite cards (`#15171D` / `#1C1F26`), white primary text, muted grey metadata and a bright lime accent (`#D7FF36`) for selected sport filters and primary actions. Live fixtures use a restrained warm outline so they are distinguishable without filling the card with warning colour. The typography uses a clear system sans-serif stack with compact, high-weight labels and readable score and fixture text.

Match cards open a dedicated match-detail screen with the event, teams, date, venue and status. The public homepage is organised around a match centre: sport filters, a live-now section when fixtures are genuinely marked live by the event team, and Yesterday / Today / Upcoming / Results / Live tabs. Match cards use actual participant names, event names, published scores, schedules and venue information from the API. No live match or score is fabricated. The same visual language is used in event pages and the authenticated management portal. Primary controls use lime with dark text; secondary controls use graphite surfaces and subtle borders.

On phones, the interface uses horizontally scrollable sport and date tabs, compact match cards, a dedicated match-detail screen and a floating bottom navigation bar. On tablets and desktops, cards expand into multi-column grids and the management portal uses a persistent sidebar and wider administration workspace.

## Responsive application experience

The frontend is an installable responsive web app (PWA). The public portal, event pages, login and management workspace share the dark match-centre visual system. Phone layouts use compact match cards, horizontally scrollable filters, touch-friendly controls and a floating bottom navigation bar. Tablet layouts adapt card and form grids. Desktop layouts use a persistent management sidebar and a wider workspace.

The UI is designed to keep tournament information prominent: live and upcoming fixtures, schedules, published results, event standings and official announcements. It does not fabricate live status or unpublished scores.
