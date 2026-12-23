# Product and permissions model

## Product boundary

Sports at Paradox 2027 is an independent application. It does not share a database, codebase, authentication provider or operational dependency with Sports OMS.

## Two surfaces

1. Public portal: no account required; only published events, announcements and published result details are visible.
2. Management portal: authentication required; content and data updates are enforced by event-scoped permissions in the API.

## Hierarchy

Department hierarchy:

`Core → Deputy Core → Super Coordinator → Coordinator → Volunteer`

Event hierarchy:

`Event Head → Event Deputy Head → Event Volunteer`

The department chain has overall authority. Event roles only apply within their assigned event. A user can hold multiple roles and assignments at the same time.

## Default permissions

| Permission | Core / Deputy | Super Coordinator | Coordinator | Volunteer | Event Head / Deputy | Event Volunteer |
|---|---:|---:|---:|---:|---:|---:|
| View assigned event management | Yes | Yes | Yes | Yes | Yes | Yes |
| Edit event page | Yes | Yes | Yes | No | Yes | No |
| Manage fixtures | Yes | Yes | Yes | No | Yes | No |
| Submit results | Yes | Yes | Yes | Yes | Yes | Yes |
| Approve results | Yes | Yes | No | No | Yes | No |
| Publish results/notices | Yes | Yes | No | No | Yes | No |
| Manage custom sections | Yes | Yes | Yes | No | Yes | No |
| Manage event volunteers | Yes | Yes | No | No | Yes | No |
| Create accounts / grant department roles | Yes | No | No | No | No | No |
| Create events | Yes | No | No | No | No | No |

The API uses assignment permission lists. The table describes defaults, not hardcoded universal permissions; Core/Deputy Core can provision narrower or broader assignment permissions.

## Public data rules

- Draft or unpublished events are not returned in the public event index.
- Unpublished announcements are never returned publicly.
- Submitted, rejected or approved results are redacted from public responses. Only published results include scores, winner and summary.
- Management endpoints require a valid bearer token.

## Official houses and competition format

The official house catalogue is fixed to these 12 entries: Sundarbans, Saranda, Nilgiri, Nallamala, Pichavaram, Bandipur, Wayanad, Namdapha, Gir, Kaziranga, Corbett and Kanha. The unauthenticated `GET /api/public/houses` endpoint exposes the canonical list to the public interface.

Every event is configured as either `INTER_HOUSE` or `OPEN`. Inter-house fixtures must associate each side with two different official houses. The participant label remains independent, so a fixture can show player/pair/team names while retaining the correct house affiliation for public display and event-wise standings. Open fixtures use free-form participant labels; house affiliation is optional. Existing fixtures can be edited to add affiliations before changing an event from Open to Inter-house. Inter-house athletics performances require a valid house affiliation; category rankings remain performance-based unless the department later defines a house-points scoring rule.

## Scoring model

For configured team sports, a simple event-wise table is calculated from published winners: points for wins and draws, with played/won/drawn/lost counters. More advanced sports-specific ranking logic must be implemented and approved per sport before use. Race rankings are performance-led, not house points tables.


## Account security

- Account creation is restricted to Core and Deputy Core.
- New passwords must be at least 12 characters.
- Users can change their password after sign-in by verifying the current password.
- The first Core account in a non-demo installation is bootstrapped through `python -m app.cli create-core`.
