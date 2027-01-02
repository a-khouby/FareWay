# SOC 2 control checklist

SOC 2 (Trust Services Criteria) audits whether a company's controls are designed well and actually followed. This checklist tracks which controls FareWay has and which are planned, so a mock audit can check each one against evidence.

**Status:** ✅ in place · 🟡 partial · ⬜ planned

## Security (Common Criteria)

| Control | Status | Evidence |
| --- | --- | --- |
| Changes are reviewed and tested before release (CC8.1) | 🟡 | CI runs tests on every push (`.github/workflows/ci.yml`); branch protection on `main` still to be turned on |
| Dependencies are monitored for vulnerabilities (CC7.1) | ✅ | Dependabot (`.github/dependabot.yml`); `pip-audit` and `npm audit` in CI |
| Secrets are kept out of source code (CC6.1) | ✅ | `.gitignore`, `.env.example`, gitleaks secret scan in CI |
| Systems are configured securely (CC6.6) | ✅ | Security headers, trusted hosts, CORS allowlist, docs off in production (`api/app/security.py`, `api/app/main.py`) |
| Activity is logged so incidents can be investigated (CC7.2) | 🟡 | Request logging with request IDs; central log storage and alerts planned |
| Users are authenticated, with MFA (CC6.1) | ⬜ | Phase 2 |
| Access is based on role and least privilege (CC6.3) | ⬜ | Phase 2 roles: traveler, booker, manager, finance admin, owner |
| Access is removed when people leave (CC6.2) | ⬜ | Phase 2: deactivate users, revoke sessions |
| Data is encrypted in transit and at rest (CC6.7) | 🟡 | HSTS in production; traveler ID numbers encrypted field by field (`api/app/crypto.py`) and masked in every response; full-disk encryption set at the database host when deployed |
| Security incidents have a response plan (CC7.3–7.4) | ⬜ | Incident response plan doc |
| Vendors are reviewed (CC9.2) | 🟡 | Anthropic is in use for the AI second opinion and receives only the expense and trip fields listed in `api/app/ai/review.py` (no names, emails, or card data). Duffel (test mode only) receives the trip's airports and dates when searching, and the traveler's name, date of birth, phone, and email only when they confirm a booking. Plaid and the hosting provider still to review. |

## Availability

| Control | Status | Evidence |
| --- | --- | --- |
| Health monitoring | 🟡 | `/api/health` endpoint; uptime monitoring planned |
| Backups and tested restores | ⬜ | Daily database backups at the host, restore test quarterly |

## Confidentiality and privacy

| Control | Status | Evidence |
| --- | --- | --- |
| No personal data in logs | ✅ | `RequestLogMiddleware` logs only method, path, status, timing |
| Card numbers never stored | ⬜ | Plaid tokens only (Phase 4) |
| Company data separated by tenant | ⬜ | Every query scoped by company (Phase 2) |
| Data retention and deletion | ⬜ | Retention policy doc |

## Outside the code

These are company practices an auditor checks, not code: security policies, employee security training, background checks, risk assessments, and an annual audit by a licensed CPA firm.
