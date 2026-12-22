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
