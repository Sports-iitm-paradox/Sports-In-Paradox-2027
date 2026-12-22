# Tournament operations upgrade

## Inter-house fixtures

For events configured as `INTER_HOUSE`, the two fixture sides are the official house names only. The API canonicalises case and rejects unknown houses or a fixture where both sides are the same house. There is no separate team-name field for an inter-house fixture.

## Group-wise points tables

Each fixture has an optional `group_name` (for example `Group A`, `Group B`, `Pool 1`). Fixtures with the same group name feed the same points table. A blank group is treated as `Overall`. Tables are generated per group, and each table includes only houses/participants assigned to fixtures in that group. Teams are listed as soon as fixtures are published; played/won/drawn/lost/points are counted only from published results.

Keep group names consistent when entering fixtures. `Group A` and `group a` are currently separate labels, so use one spelling consistently within an event.

## Refresh behaviour

- Public match centre: refreshes every 20 seconds while visible.
- Public event page: refreshes every 20 seconds while visible.
- Admin fixture queue: refreshes every 12 seconds while visible.
- Admin athletics results: refreshes every 15 seconds while visible.
- Admin announcements: refreshes every 20 seconds while visible.
- Returning to an app tab triggers an immediate refresh.

This is polling, not WebSockets. It avoids stale pages without requiring another real-time service. API responses send `Cache-Control: no-store` to prevent stale browser/CDN responses.

## Google Drive banners

Paste a Google Drive share link in the banner URL field. In Drive, set General access to **Anyone with the link · Viewer**. The frontend extracts the file ID and renders the Drive thumbnail URL at a 1600px size. The file must be an image and public-link accessible. Google Drive can still throttle or block hotlinking; for critical event-day banners, use a stable public image host if the Drive thumbnail is unavailable.

## Faster result entry

The result form now has two labelled score fields and an optional summary that is generated automatically when left blank. For Inter-house fixtures, select the winning house or Draw. The existing submit → approve → publish permissions remain in place so an unverified result cannot become public.

## Database update required

The new `matches.group_name` column is added by the existing schema initializer. After deploying this release, run once from a trusted local machine with the Neon **direct** connection URL in `backend/.env`:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m app.cli init-db
```

Do not run `clear-data`. This update preserves all existing users, events, fixtures and results.

## Event group assignment and poster layout

The management sidebar includes a dedicated **House groups** workspace for Inter-house events. Create pool names (for example Group A, Group B), then assign each official house to one group. A house can only be assigned once within an event. The assignments are stored in the event's existing `page_config.house_groups` JSON field, so no database migration is required.

Fixture entry offers the saved group names. If a fixture's two houses belong to the same configured pool and no explicit group is selected, its group is inferred from the assignment. Published standings show all assigned houses, including houses with zero played matches. Fixtures between houses assigned to different pools remain in Overall unless an explicit group is selected.

Event artwork is presented as a compact poster card at the top-right of the event heading instead of a full-width banner. Existing image URLs and supported Google Drive links continue to use the existing image URL conversion.

## Event page content workflow

Use the dedicated **Page content** admin workspace to manage participant-facing information. It supports rulebook links (including Google Drive share links) and custom content blocks for text/instructions, links, images and tables. Each block can be edited, hidden from the public page or deleted. The **Event page** workspace remains for event identity, poster, publishing state and module visibility.
