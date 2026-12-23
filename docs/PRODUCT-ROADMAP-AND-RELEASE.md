# Sports at Paradox 2027: Product roadmap and release boundary

## Product objective

Create one authoritative platform for students and event teams. Published fixtures, results, announcements, documents and instructions should be managed once and distributed through the public portal and relevant subscribed channels.

## Release contents

The current Student Hub foundation includes:
- Cross-content search across published events, fixtures, houses, venues and announcements.
- Public announcement filtering by urgency.
- Per-match iCalendar export.
- Offline fallback for previously loaded public GET data, with a visible stale/offline warning.
- PWA shell cache version refresh.
- Pichavaram canonicalisation and backward-compatible legacy input handling.

## Next implementation increments

### A. Unified communication
- Announcement categories and audience targeting stored in the database.
- Student subscriptions to sports, events and houses.
- Web Push using VAPID, with permission lifecycle and subscription revocation.
- Delivery receipts, retry queue, scheduled publishing and notification preferences.
- Automatic announcement creation for fixture changes, with human review before publication for high-impact changes.
- Email integration through a configured provider.

### B. Student accounts and personalisation
- Optional student identity and profile.
- Followed events, sports and houses synchronised server-side.
- My Schedule, saved fixtures and reminders.
- Calendar export for selected events and schedules.
- Notification preference centre.

### C. Event-team operations
- Unified operational command centre.
- Bulk fixture editing with preview, clash validation and confirmation.
- Task ownership, deadlines, dependencies and readiness checklists.
- Announcement templates and scheduling.
- Faster sport-specific result entry and review queues.
- Document versioning and audience-aware publishing.

### D. Tournament engine
- Sport-specific competition and scoring models.
- Configurable group-stage rules, qualification and tie-breakers.
- Knockout bracket generation and advancement.
- Venue/time conflict detection.
- Auditable recalculation of standings and points.

### E. Production engineering
- Distributed event fan-out (managed Redis/pub-sub or equivalent).
- Background worker and durable notification queue.
- Cache invalidation and database connection-pool tuning.
- Observability, alerting and SLO dashboards.
- Load tests at 1k, 2.5k and 5k concurrent viewers.
- Independent security review and penetration testing.
- Disaster recovery and restore drills.

## Architecture rules

1. PostgreSQL remains the authoritative source of truth.
2. Public data is read-only to anonymous users.
3. Every administrative mutation is authorised on the backend.
4. Domain changes emit durable events through an outbox.
5. Side effects (email, push, export generation) run asynchronously and are retryable.
6. All critical writes are idempotent and auditable.
7. Public offline caches are bounded and explicitly marked stale.
8. Private, authenticated and administrative API responses are never placed in the public offline cache.

## Acceptance gates

A phase is not complete until it has:
- API and UI tests.
- Permission and tenant/event isolation tests.
- Migration and rollback notes.
- Accessibility review.
- Desktop and mobile verification.
- Performance measurements.
- Deployment and recovery instructions.
