# Sports at Paradox 2027 — Match Centre UI

The current interface follows the supplied dark sports-score app references.

## Visual system

- Application background: `#08090D`
- Raised background: `#0E1015`
- Cards: `#15171D` and `#1C1F26`
- Main text: `#F4F5F7`; secondary text: `#9298A3`
- Primary selection/action: lime `#D7FF36`
- Live-match outline: muted warm coral `#EF8B73`
- Typography: readable system sans-serif, compact labels, bold score numerals
- Cards: compact graphite surfaces with subtle borders and restrained radii; no gradients, glow effects, promotional art or fake sports data

## Public experience

The public home screen opens directly into sport filters and the match centre. Sport selection filters both fixtures and the competition directory. Fixtures are grouped by Yesterday, Today, Upcoming, Results and Live. Live cards appear only when an event team marks a fixture as live. A fixture opens a dedicated match-detail screen with its event, participants, status, date, time, venue and published result. Unapproved result details remain hidden by the API.

The public portal remains unauthenticated. It does not display fabricated live scores, player statistics, broadcast links or match events that are not stored in the platform.

## Management experience

The same design language is used in the authenticated management portal. Event team members with fixture permissions can create fixtures and set them to upcoming, live, in progress, postponed or cancelled. Fixture status values are validated by the backend. Matches with submitted, approved or published results are locked against generic status changes. Result details continue through the submit, approve and publish workflow. Result publication is the only path that marks a match completed.

## Responsive behaviour

- Phones: compact vertical fixture list, horizontally scrollable sport/date filters, safe-area-aware floating bottom navigation and full-width match detail.
- Tablets: adaptive event grids and form layouts.
- Desktop: two-column match cards where space allows, persistent management sidebar and wider workspace.

## Files

- `frontend/src/clutchtime-ui.css`: current final design layer.
- `frontend/src/App.tsx`: public match centre, match detail and management views.
- `frontend/public/manifest.webmanifest`: installed app colour and icon configuration.
- `backend/app/main.py`: public fixture/detail feeds and validated fixture statuses.
