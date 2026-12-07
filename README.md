# Regulatory Readiness Check: DPDPA Compliance Enablement & Privacy Readiness Platform

A first-interaction layer for Indian enterprises preparing for the **Digital Personal Data Protection Act, 2023** and the **DPDP Rules, 2025**.
A prospective client learns the law, runs an adaptive scoping assessment, gets a deterministic gap analysis, asks a cited AI assistant,
downloads a preliminary readiness report and, if they choose, requests professional help.

> **Status:** working MVP across all six modules. Regulatory content is `draft_pending_legal_review`: have a qualified reviewer sign off before showing it to clients.
> The tool gives educational guidance, not legal advice.

## Key dates the platform is built around
| Date | What commences |
|---|---|
| 13 Nov 2025 | Board constitution, definitions (Rules 1, 2, 17-21) |
| 13 Nov 2026 | Consent Manager registration (Rule 4) |
| **13 May 2027** | Core obligations: notice, consent, security safeguards, breach, erasure, rights, children, SDF, cross-border (Rules 3, 5-16, 22, 23) |

Every provision and control stores its own effective date; the engine and the UI show "in force" vs "commences in N days".

## Modules
| # | Module | Where | What it does |
|---|---|---|---|
| 1 | Knowledge Centre | `services/knowledge`, `pages/knowledge-centre` | Searchable, sourced library of Act sections, Rules and guidance, with commencement badges and a live countdown, plus the control mappings |
| 2 | Assessment Engine | `services/assessment`, `pages/assessment` | Profile questions drive which control questions appear (conditional logic); answers validated, saved, versioned, immutable once completed |
| 3 | AI Assistant | `services/ai` | RAG over the library: BM25 retrieval (pluggable), cited answers, PII redaction, prompt-injection refusal, citation validation, expert-review flags; optional LLM drafting |
| 4 | Gap and Risk Engine | `services/compliance/rules.py` | Deterministic rules. Applicability, implementation (evidence-adjusted) and risk (likelihood x impact) kept as separate dimensions, each with a reasoning trace |
| 5 | Readiness Report | `services/reporting` | 10-section report as PDF (ReportLab) and HTML (Jinja2, autoescaped) |
| 6 | Business Engagement | `services/leads`, `pages/consultation` | Consent-gated consultation requests become leads; internal role-based dashboard with status history and activity log |

## Run it
```bash
# Option A: Docker (Postgres + API + web on http://localhost:8080)
cp .env.example .env     # set POSTGRES_PASSWORD and SECRET_KEY (python -c "import secrets;print(secrets.token_urlsafe(48))")
docker compose up --build

# Option B: local dev (SQLite, no Docker)
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
uvicorn app.main:app --reload            # http://localhost:8000/docs  (creates tables and seeds on first start)
cd ../frontend && npm install && npm run dev   # http://localhost:5173

# Tests
cd backend && pytest -q
cd frontend && npm run build
```
Create an internal (consultant / admin) user for the leads dashboard:
```bash
cd backend && INTERNAL_USER_PASSWORD='Choose-A-Strong-Passw0rd' python -m app.scripts.create_internal_user you@firm.com "Your Name" platform_admin
```
Set `ANTHROPIC_API_KEY` to let an LLM draft assistant answers. Output is accepted only if every citation matches a retrieved source; otherwise the retrieval-only answer is used.

## Legal content: what changed from the research notes
The primary-source check found two points that would have produced wrong client guidance:
- **Security safeguards are Section 8(5), not 8(4).** 8(4) covers appropriate technical and organisational measures; 8(5) is the "reasonable security safeguards" duty (highest penalty tier) detailed in Rule 6. The control mappings and a test (`test_security_safeguards_map_to_section_8_5_not_8_4`) reflect this.
- **Only Rule 4 (Consent Managers) commenced on 13 Nov 2026.** The substantive obligations commence on 13 May 2027. Dates are computed from the gazette's relative periods.

Sources: [DPDP Act 2023 (India Code)](https://www.indiacode.nic.in/bitstream/123456789/22037/2/a2023-22.pdf) · [DPDP Rules 2025 (MeitY gazette)](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf).
Data lives in `regulatory-data/` as versioned JSON (`act/`, `rules/`, `notifications/`, `control-mappings/`, `assessment/`) and is loaded idempotently. Items not yet reviewed are flagged in the UI. Details to verify against the gazette before launch: Third Schedule erasure periods (Rule 8) and the Fourth Schedule exemptions (Rule 12) are referenced, not reproduced.

## Security and DevSecOps
- **Design:** tenant isolation by scoped lookups (404 for foreign IDs), DB-backed RBAC (client vs internal roles are disjoint), append-only audit log, bcrypt + lockout, secure headers, redaction of Aadhaar/PAN/phone/email in free text, AI isolation by construction (index holds only public content).
- **CI (`.github/workflows`):** `ci.yml` runs backend tests and the frontend build. `security.yml` runs Gitleaks, Semgrep (community + `security/semgrep` project rules), Trivy (deps, IaC, images), Checkov and an OWASP ZAP baseline against the compose stack, failing on findings.
- **Threat model:** `security/threat-model/THREAT_MODEL.md` maps each threat to its mitigation and test. **Infra:** `infrastructure/terraform` (KMS, private encrypted Postgres, encrypted S3, CloudTrail).

## Honest limitations
- **Retrieval is BM25, not pgvector yet.** The `Index.search` contract is small so a pgvector retriever can replace it. The compose image already includes pgvector.
- **Auth is built-in JWT.** Swap for Keycloak/OIDC for enterprise SSO. Login throttling is in-process; use the gateway/Redis behind multiple replicas.
- Tests run on SQLite. Alembic migration is generated and checked for drift on SQLite; run the suite against Postgres in CI before production.
- Terraform is not applied or validated in the authoring environment. The frontend is typechecked, built and component-tested but not click-tested in a real browser.
- The control set is a baseline of 23 controls and is not an exhaustive legal analysis.

## Layout
```
backend/app/{api/v1,core,models,schemas,services/{knowledge,assessment,ai,compliance,reporting,leads},scripts}  backend/alembic  backend/tests
frontend/src/{pages,components,services,types}
regulatory-data/{act,rules,notifications,control-mappings,assessment}
infrastructure/{terraform,docker}   security/{semgrep,zap,threat-model}   .github/workflows
```
