# UI release — v1.7.0

Historical UI release notes. The pastel stylesheet described here was a temporary design iteration and is no longer part of the active frontend. The current source of truth is `frontend/src/styles.css`, `frontend/src/clutchtime-ui.css` and `frontend/src/production-polish.css`.

## Visual system

- Warm blush canvas, soft lavender navigation surfaces, warm cream hero/login surfaces.
- Lavender, butter, sage, coral and seafoam card accents.
- Near-black text and primary buttons.
- Avenir/Segoe UI/system sans-serif stack with lighter headlines and regular body copy.
- Rounded information cards, simple form controls and quiet separators.

## Responsive behavior

Public event cards, event pages, login and admin management are responsive. Phones use bottom navigation and touch-sized controls. Tablets use responsive multi-column grids. Desktop retains a persistent management sidebar and expanded content area.

## Validation status

CSS syntax and repository packaging are checked in this release. Backend API tests should be run with `cd backend && python -m pytest -q`. A full frontend production build should be run with `cd frontend && npm install && npm run build`; the production build is not claimed as passed unless completed in the target environment.
