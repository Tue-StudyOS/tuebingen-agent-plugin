# Security policy

Do not open a public issue for a suspected vulnerability or include credentials, tokens, cookies, portal HTML, documents, or personal data in reports.

Report vulnerabilities privately through [GitHub Security Advisories](https://github.com/Tue-StudyOS/tuebingen-agent-plugin/security/advisories/new). Include the affected version, impact, reproduction using synthetic data, and a proposed mitigation when available.

Supported security fixes target the latest release. Operators should pin the lockfile, run the dependency audit, use TLS, keep `PUBLIC_BASE_URL` stable, restrict allowed hosts and origins, run SQLite persistence on one trusted instance, protect and back up the state encryption key separately from the database, and rotate deployment secrets independently of university accounts.
