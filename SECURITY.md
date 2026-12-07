# Security policy

## Reporting a vulnerability
Please report privately to the repository owner via GitHub Security Advisories ("Report a vulnerability") instead of a public issue.
Include steps to reproduce and impact. We aim to acknowledge within 3 working days.

## Scope notes
- Do not test against systems you do not own. Use a local `docker compose` instance.
- The application must never be fed real personal data. If you find a path that stores or echoes identifiers that should have been redacted, that is a valid finding.

## Built-in controls
Tenant isolation at the query layer, role-based access with DB-backed authorisation, audit logging, redaction of personal identifiers, AI prompt-injection and citation validation, secure headers, non-root read-only containers, and CI gates (Gitleaks, Semgrep, Trivy, Checkov, ZAP). See `security/threat-model/THREAT_MODEL.md`.
