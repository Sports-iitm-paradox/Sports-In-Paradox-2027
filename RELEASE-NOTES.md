# Release notes: Tournament operations upgrade

- Inter-house fixture sides are official house names only (for example, Sundarbans vs Nilgiri).
- Added optional group/pool assignment to fixtures.
- Points tables are now split by group and show only the houses/participants assigned to each group; results are counted only after publication.
- Added automatic refresh to admin fixture, athletics result and announcement screens, plus tab-focus refresh.
- Disabled response caching for API calls to reduce stale data.
- Google Drive share links are accepted for event banners and image sections when shared as Anyone with the link / Viewer.
- Result entry uses two direct score fields and auto-generates the summary if left blank.

See `docs/TOURNAMENT-OPERATIONS-UPGRADE.md` for deployment and usage details.
