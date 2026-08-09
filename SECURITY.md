# Security policy

Do not open a public issue for a suspected vulnerability or include credentials, tokens, cookies, portal HTML, documents, or personal data in reports.

Report vulnerabilities privately through [GitHub Security Advisories](https://github.com/Tue-StudyOS/tuebingen-agent-plugin/security/advisories/new). Include the affected version, impact, reproduction using synthetic data, and a proposed mitigation when available.

Supported security fixes target the latest release. Operators should pin the lockfile, run the dependency audit, use TLS, validate Auth0 issuer/audience/expiry, restrict allowed hosts and origins, keep one trusted process for v0.1 sessions, and rotate deployment credentials independently of university accounts.
