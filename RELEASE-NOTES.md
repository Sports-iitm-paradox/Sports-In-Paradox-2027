# Release notes: Tournament operations upgrade

- Inter-house fixture sides are official house names only (for example, Sundarbans vs Nilgiri).
- Added optional group/pool assignment to fixtures.
- Points tables are now split by group and show only the houses/participants assigned to each group; results are counted only after publication.
- Added automatic refresh to admin fixture, athletics result and announcement screens, plus tab-focus refresh.
- Disabled response caching for API calls to reduce stale data.
- Google Drive share links are accepted for event banners and image sections when shared as Anyone with the link / Viewer.
- Result entry uses two direct score fields and auto-generates the summary if left blank.

See `docs/TOURNAMENT-OPERATIONS-UPGRADE.md` for deployment and usage details.

## Event page readability and content management update

- Added a dedicated Page content workspace in the admin sidebar for rulebooks and participant-facing information blocks.
- Added rulebook title, Google Drive/PDF URL and description fields. Saving enables the Rules module and publishes the configured link on the public event page.
- Kept custom information blocks manageable with create, edit, visibility toggle and delete actions, using the existing section APIs.
- Moved the event poster into the right-hand side of the public event hero with responsive sizing and a compact mobile layout.
- Reworked house assignment and public-page module controls for stronger contrast, larger labels and clearer selected/assigned states.
- Backend regression suite: 32 passed. Frontend TSX syntax transpilation passed; full Vite build could not be run because npm dependency installation timed out in this environment.


## Event page reliability and layout update

- Rebuilt the event hero as a balanced content-and-poster grid with responsive desktop and mobile layouts.
- Added Google Drive poster URL parsing for common share-link forms and a fallback sequence for image delivery.
- Added a clear poster-unavailable state instead of leaving a broken-image icon on the public event page.
- Added an event poster preview to the admin event settings page so teams can verify the image before saving.
- Improved event information readability and empty-state contrast.
- No database schema changes are required.


## Fixture and results workflow refinement

- Redesigned fixture cards into a balanced information-and-actions layout. Fixture details now remain readable, while status and management controls wrap cleanly on mobile.
- Removed the redundant `NONE` result-state badge from fixtures that do not yet have a result.
- Consolidated the active match state to **Live**. Legacy `IN_PROGRESS` values are accepted for compatibility but normalised to `LIVE` in API responses and when saved.
- Removed the duplicate In progress option from fixture status controls.
- Replaced raw `side_a` and `side_b` labels in public results with a clean scoreline. The score is shown as two values separated by a colon, alongside the actual participant names.
- Improved result and fixture typography, spacing, contrast, and responsive behaviour.
- No database migration is required.


## Duplicate house-name cleanup

- Fixture rows no longer repeat a house label beneath the participant name when both refer to the same house. Comparison is trimmed and case-insensitive to avoid false mismatches caused by whitespace or casing.
- Public results suppress a result summary when it simply repeats both participant names and the already-visible numeric scoreline.
- Distinct participant/team names and genuinely descriptive result summaries remain visible.


## Public match display consistency

- Added one shared, normalized house-affiliation check and applied it to the match centre, fixture list, and individual match page. A house is not repeated beneath a participant when the participant name is already that house (case, whitespace, punctuation, and Unicode-normalization differences are ignored).
- Added a shared redundant-summary check so a score summary that merely repeats both participants and a numeric score is not shown below the scoreline.
- Result submission no longer auto-generates a duplicate textual score summary when the structured score fields already contain the result.
- Match-centre fixtures now use a single full-width column so one result does not sit in half of a wide desktop layout with an empty column beside it.
- Backend test suite: 32 passed. Frontend production build could not be verified because dependency installation timed out in this environment; run the Vercel build after pushing.


## Match centre and live operations reliability update

- Public match cards now use the full available content width instead of leaving a half-empty second grid column when only one fixture is present.
- Match card typography and spacing are scaled for desktop while retaining a compact mobile layout.
- Inter-house fixtures no longer render a second house-affiliation line beneath the house participant name, on either the match centre or match detail page.
- Redundant result summaries that repeat both participant names and the numeric score are replaced with a concise full-time label.
- Public event and match detail pages refresh when the browser tab becomes visible again, in addition to their periodic refresh.
- The admin overview refreshes from the server every 15 seconds while visible, so event changes made by another authorised team member appear without a manual reload.
- Event team assignments and the activity log now refresh automatically while their pages are open.
- Existing last-known data remains visible if a background refresh temporarily fails.

## Structured event page content and module cleanup

- Removed duplicate public module choices for Standings (alias of Points table) and Draws/Pairings (schedule/fixture views). Existing saved aliases are normalized on public event pages to prevent duplicate navigation entries.
- Added the persistent `event_page_content` database table for event-scoped category, route, gallery, venue and participant entries.
- Added authenticated create, edit, visibility-toggle and delete API endpoints for structured event content. Every record is scoped to its event and protected by the existing `manage_sections` permission.
- Added dedicated management controls in Page content for the structured content types, with edit-in-place fields, visibility controls and deletion.
- Structured entries are returned with event data and rendered in their corresponding public page modules. Adding the first entry automatically enables its module.
- The existing dedicated rulebook editor remains the sole Rules editor. Legacy custom information blocks remain readable/editable for compatibility, but are no longer the primary workflow for section content.
- Database setup: run `python -m app.cli init-db` from the backend directory against the production Neon database before deploying. The command creates the new table without deleting existing data.


## Public navigation and structured content TypeScript correction

- Removed the unreachable `RULES` comparison from the structured content kind union. Rulebook links continue to render in the dedicated Rules section.
- Public mobile bottom navigation uses React Router links for route navigation and buttons for in-page section scrolling, including when activated from a nested public page.
- Added visible keyboard focus treatment and consistent tap targets for mobile navigation controls.
- Added an always-available `Public portal` link to the admin top bar. It opens the public portal in the same session without signing the user out.

## Platform reliability and live-update improvements

- API requests now have a 15-second timeout and return clearer network/timeout errors instead of leaving screens waiting indefinitely.
- Safe GET requests retry once after transient network failures or gateway/service errors (502, 503, 504). Mutations are never automatically retried, avoiding accidental duplicate writes.
- Successful create/update/delete actions broadcast a local data-change event. Public home, event pages, match pages, and the admin overview refresh immediately when relevant mutations complete, while their existing periodic and visibility refreshes remain as a fallback.
- Expired authenticated sessions now trigger an explicit navigation back to team sign-in rather than leaving the admin interface in a stale state.
- Added a persistent offline indicator so operators know when live updates cannot be received.
- Bumped the service-worker shell cache version to invalidate the previous cached application shell after deployment.

### Validation
- Backend test suite: 32 passed.
- Frontend production build was not verified in this environment because dependency installation timed out. Run `npm install --no-audit --no-fund` and `npm run build` in the frontend directory or confirm the Vercel deployment build before promoting this archive.

## Production-scale tournament operations foundation

- Added a durable `platform_events` outbox. Domain mutations logged through the audit helper commit their change signal in the same transaction.
- Added a public Server-Sent Events endpoint with `Last-Event-ID` resume support, bounded 25-second connections and automatic browser reconnection. Public and administrative views now refetch relevant data on server-side change signals while retaining periodic refresh as a fallback.
- Added an operational Command Centre with live matches, pending match and athletics results, draft announcements and venue/time conflict detection.
- Added round-robin fixture generation using the circle method, including odd participant counts and Inter-house validation.
- Added single-elimination bracket generation for power-of-two fields from 2 to 64 entrants. Publishing a verified winner advances that participant into the next round.
- Added idempotency-key protection to result submission and rejection of duplicate submissions while a result is already in review or published.
- Result-entry forms now preserve unsent drafts in per-tab session storage and restore them after a reload.
- Added pagination parameters to admin fixture retrieval and query indexes for match queues, public announcements and audit history.
- Added a k6 public API load-test profile and deployment instructions for schema initialization and production validation.

### Validation and limitations
- Backend test suite: 36 passed, including round-robin generation, knockout winner advancement, command-centre access and result idempotency.
- Frontend TSX/TS source parses successfully. A full frontend type-check/build was not possible because React/Vite dependencies could not be installed in this environment; confirm with the Vercel build before production deployment.
- The current SSE feed polls the durable outbox from serverless instances. It provides push-triggered refresh and reconnect recovery, but it is not a measured 1,000+ viewer fan-out solution. A managed pub/sub/realtime layer and a production load test remain required before claiming that concurrency level.
- Non-power-of-two knockout byes, double elimination, automatic group-to-knockout qualification and sport-specific tie-breaks are not yet automated.


## Tournament fixture workflow correction

- Corrected the official house spelling to **Pichavaram** across the public and admin interfaces.
- Legacy `Pichavram` values are accepted as input aliases but canonicalised to `Pichavaram`; the schema initializer also normalises stored match affiliations, performance affiliations and configured house-group JSON.
- Inter-house single round-robin generation now derives participants directly from the selected saved group. Coordinators do not re-enter house names.
- The generator creates each unordered pair exactly once, with `n × (n − 1) / 2` fixtures.
- Venue, first-match date/time and the interval between fixtures are explicit schedule inputs.
- Existing draft fixtures in the selected group require an explicit replacement confirmation. Submitted, approved or published results are never overwritten.
- Added API coverage for group-based generation, unique pairings, schedule fields and replacement protection.


## Sidebar scroll correction

- The management sidebar now has its own vertical scroll container on desktop and mobile.
- The navigation list can scroll independently when the available viewport height is shorter than the full menu.
- The season card, sign-out action, and public-portal link remain part of the sidebar and are reachable by scrolling.
- Added a restrained scrollbar treatment consistent with the existing dark-and-gold interface.
- No fixture, tournament-generation, database, migration, public-portal, or existing admin workflow files were replaced as part of this correction.
