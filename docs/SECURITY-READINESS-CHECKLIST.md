# Security readiness checklist

No software can be guaranteed impossible to hack. The objective is prevention, detection, containment and recovery.

## Before production launch
- [ ] Replace persistent localStorage bearer-token handling with a reviewed secure session design (HttpOnly, Secure, SameSite cookies plus CSRF protection where applicable).
- [ ] Implement short-lived access sessions, refresh rotation, revocation and logout-all-sessions.
- [ ] Add rate limits and abuse controls to login, password changes and expensive public endpoints.
- [ ] Verify object-level authorisation for every event-scoped API, including exports and documents.
- [ ] Add strict request-size limits, validation and safe file handling.
- [ ] Review CORS, CSP, HSTS, cookie and cache headers in the deployed environment.
- [ ] Add dependency scanning, secret scanning, SAST and software bill-of-materials generation.
- [ ] Use least-privilege database credentials and managed secrets.
- [ ] Encrypt backups, test restoration and document incident response.
- [ ] Add structured security logs and alerts without recording passwords, tokens or sensitive payloads.
- [ ] Run OWASP ASVS/API Top 10 testing and independent penetration testing.
- [ ] Test rate limits, concurrent load, database pool exhaustion and failure recovery.

## Release note
The current release does not claim full security certification or penetration-test completion. Security controls must be verified in the deployed environment.
