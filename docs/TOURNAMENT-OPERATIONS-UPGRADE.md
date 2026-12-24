# Tournament operations upgrade

## Inter-house fixtures

For events configured as `INTER_HOUSE`, the two fixture sides are the official house names only. The API canonicalises case and rejects unknown houses or a fixture where both sides are the same house. There is no separate team-name field for an inter-house fixture.

## Group-wise points tables

Each fixture has an optional `group_name` (for example `Group A`, `Group B`, `Pool 1`). Fixtures with the same group name feed the same points table. A blank group is treated as `Overall`. Tables are generated per group, and each table includes only houses/participants assigned to fixtures in that group. Teams are listed as soon as fixtures are published; played/won/drawn/lost/points are counted only from published results.

Keep group names consistent when entering fixtures. `Group A` and `group a` are currently separate labels, so use one spelling consistently within an event.

## Real-time delivery and recovery

The public portal now opens a Server-Sent Events (SSE) connection at `/api/public/stream`. Domain writes that pass through the audit helper create a durable `platform_events` outbox row in the same database transaction. Connected clients receive a lightweight change signal and refetch the public resource through the existing API. SSE reconnects automatically and resumes from `Last-Event-ID`; the stream is intentionally bounded to 25 seconds per function invocation so the browser reconnects rather than holding a Vercel function open indefinitely.

The existing visibility refresh and periodic refresh remain as recovery paths when the stream is unavailable. SSE is one-way server-to-browser delivery; authenticated coordinator writes continue to use HTTPS API requests. This implementation is not a WebSocket service and does not yet establish a measured capacity for thousands of concurrent viewers. The durable database polling stream is a transitional design; production-scale fan-out should move to a managed pub/sub layer (for example, a dedicated Redis-compatible service or managed realtime provider) before the event-day traffic test.

## Database connection use

The public home page reads events, fixtures and announcements through one `GET /api/public/home` request and one short-lived SQLAlchemy session. The existing individual public feed endpoints remain available for direct consumers. The SSE feed reads only event IDs and closes its database session before yielding data to the browser, so slow clients do not hold pooled connections while receiving updates. If the bounded database pool is still saturated, the API returns `503` with `Retry-After` instead of an unhandled server error; GET clients retry once.

## Tournament generation and command centre

- `POST /api/admin/events/{event_id}/generate/round-robin` creates a single round-robin fixture set using the circle method, supports odd participant counts with a bye, validates official house names for Inter-house events, and refuses to overwrite fixtures with results. Existing draft fixtures require explicit `replace_drafts: true`.
- `POST /api/admin/events/{event_id}/generate/single-elimination` creates a seeded knockout tree for power-of-two fields (2–64 entrants). Publishing a match result advances its winner into the linked next-round slot. A knockout match cannot be published without a winner. Non-power-of-two fields/byes and double-elimination formats are not yet automated.
- `GET /api/admin/command-centre` returns the authorised user's live matches, pending results, upcoming fixtures, same-venue/same-minute conflicts, and draft announcement count.
- `GET /api/admin/events/{event_id}/matches` accepts `limit` (1–250) and `offset` parameters.
- Public fixture feeds are paged in batches of up to 100. The home feed indicates whether more pages exist; the match centre fetches additional batches only when a visitor asks for them.
- Result submission accepts an `Idempotency-Key` header. Repeated submissions with the same key replay the first response, while a new submission is rejected if the match already has a result in review or publication.

Standings continue to be derived from published results and the event's scoring configuration. Sport-specific tie-break rules, automatic group-to-knockout qualification, seeded byes and double-elimination formats are not yet automated and must be configured as a separate format-specific workflow.

## Google Drive banners

Paste a Google Drive share link in the banner URL field. In Drive, set General access to **Anyone with the link · Viewer**. The frontend extracts the file ID and renders the Drive thumbnail URL at a 1600px size. The file must be an image and public-link accessible. Google Drive can still throttle or block hotlinking; for critical event-day banners, use a stable public image host if the Drive thumbnail is unavailable.

## Faster result entry

The result form now has two labelled score fields and an optional summary that is generated automatically when left blank. For Inter-house fixtures, select the winning house or Draw. The existing submit → approve → publish permissions remain in place so an unverified result cannot become public.

## Database update required

Schema updates are tracked in `schema_migrations` and applied forward once by `init-db`. Revisions 1 and 2 add legacy compatibility/session revocation fields and announcement edit timestamps while preserving existing accounts and tournament data. After deploying this release, run once from a trusted local machine with the Neon **direct** connection URL in `backend/.env`:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m app.cli init-db
```

Do not run `clear-data`. This update preserves all existing users, events, fixtures and results.

Changing an account password increments its session version. Previously issued access tokens stop working, and the current browser receives a replacement token so the user can continue working.

## Event group assignment and poster layout

The management sidebar includes a dedicated **House groups** workspace for Inter-house events. Create pool names (for example Group A, Group B), then assign each official house to one group. A house can only be assigned once within an event. The assignments are stored in the event's existing `page_config.house_groups` JSON field, so no database migration is required.

Fixture entry offers the saved group names. If a fixture's two houses belong to the same configured pool and no explicit group is selected, its group is inferred from the assignment. Published standings show all assigned houses, including houses with zero played matches. Fixtures between houses assigned to different pools remain in Overall unless an explicit group is selected.

Event artwork is presented as a compact poster card at the top-right of the event heading instead of a full-width banner. Existing image URLs and supported Google Drive links continue to use the existing image URL conversion.

## Event page content workflow

Use the dedicated **Page content** admin workspace to manage participant-facing information. Rulebooks use the document fields and remain hidden drafts until shown on the public page. Categories, routes, venues, gallery items and participant entries have their own metadata fields, validated by `backend/app/content_schema.py` and stored in event-scoped `event_page_content` rows. New entries are hidden drafts; review them, then choose **Show on page**. Hide a visible entry before editing it. Gallery entries require an image URL. Older custom blocks remain available for compatibility, but new content should use the structured manager.

## Announcement lifecycle

Announcements follow a draft → published → withdrawn workflow. Event managers can edit and delete drafts. Publishing rights control both publishing and withdrawal; a published notice must be withdrawn before it can be edited or deleted. Mutations are written to the audit log and publish changes through the durable event feed. Titles are limited to 180 characters, messages to 8,000 characters, and priority is restricted to Normal, Important or Urgent.
