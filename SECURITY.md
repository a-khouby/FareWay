# Security

## Reporting a vulnerability

Please report security issues privately through GitHub's **Report a vulnerability** button on the Security tab, not in public issues.

## How FareWay addresses the OWASP Top 10:2025

| Risk | What's in place now | Planned |
| --- | --- | --- |
| A01 Broken Access Control | CORS limited to FareWay's own web app; trusted-host check | Role-based permissions checked on every endpoint, deny by default; users can only see their own company's data |
| A02 Security Misconfiguration | Security headers on every response; API docs off in production; settings from environment variables | Production CSP and HSTS at the web host |
| A03 Software Supply Chain Failures | Pinned versions and lockfiles; Dependabot; `pip-audit` and `npm audit` in CI | Signed releases |
| A04 Cryptographic Failures | HTTPS enforced in production (HSTS); no secrets in code; Known Traveler and frequent flyer numbers, and the traveler's date of birth and phone, encrypted in the database (Fernet, key from `FIELD_ENCRYPTION_KEY`) and only shown masked; production refuses to run without a real key | Encrypted database and backups at the host; card data never stored (Plaid tokens only) |
| A05 Injection | Database access through SQLAlchemy with bound parameters; React escapes all output by default; uploaded files are checked by their contents (not their names), stored under random names outside the web app, and size-limited; Excel files are parsed with protection against malicious XML | Input validation on every endpoint with Pydantic models (already on booking: offer IDs must match Duffel's format, and traveler details are checked) |
| A06 Insecure Design | AI only suggests and never changes data; a person makes every decision; only judgment calls are sent to AI, with no names, emails, or card details; booking needs an explicit confirmation, rechecks prices first, and the Duffel client refuses live tokens so only test bookings are possible; expense text is treated as untrusted and AI answers must match a fixed schema | Threat model per feature |
| A07 Authentication Failures | — | Managed sign-in with MFA, secure session cookies, login rate limits |
| A08 Software or Data Integrity Failures | CI must pass before changes are trusted; secret scanning | Branch protection on `main`; audit trail of every expense change |
| A09 Security Logging & Alerting Failures | Every request logged with an ID (no personal data in logs) | Alerts on repeated failed logins and errors |
| A10 Mishandling of Exceptional Conditions | Generic error messages with no internal details; request size limits; timeouts on Duffel calls, with a fallback to the test inventory when Duffel is down | Retries with backoff for outside services |

## Security testing

Every push runs:

- 23 API tests, including attack-style probes: path traversal, hidden files (`.env`, `.git`), hostile query strings, oversized and malformed requests, disallowed HTTP methods, CORS from unknown sites, and production-only settings
- `bandit` static code scan for Python security issues
- `pip-audit` and `npm audit` for vulnerable dependencies
- `gitleaks` scan for committed secrets

The API runs with `--no-server-header` so responses don't reveal the server software.

## SOC 2

SOC 2 is an independent audit of how a company runs its systems over time, so code alone can't "pass" it. FareWay is built to follow SOC 2 practices so that an audit would be straightforward. See [docs/soc2-controls.md](docs/soc2-controls.md).
