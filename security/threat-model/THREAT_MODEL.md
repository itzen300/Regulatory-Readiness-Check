# Threat model (STRIDE) for the DPDPA Readiness Platform

**Assets:** organisations' self-declared control status and notes (business-confidential), account credentials, the regulatory knowledge base (integrity matters), consultation leads (contact data), audit logs.
**By design the platform never asks for personal data records, Aadhaar numbers, customer databases or patient records.** Free text is redacted for common Indian identifiers (Aadhaar, PAN, phone, email) as a backstop, not a guarantee.

**Trust boundaries:** Browser to API (untrusted client), API to database, API to optional LLM provider (outbound), CI/CD to registry, internal staff to client data (consent-gated).

| # | STRIDE | Threat | Mitigation in code | Test / gate |
|---|---|---|---|---|
| 1 | Spoofing | Credential stuffing or brute force on login | bcrypt (cost 12), 12+ char policy, per-IP+email lockout, constant-time compare with dummy hash, audit of failures | `test_login_lockout_after_repeated_failures` |
| 2 | Spoofing | Forged or replayed JWT | HS256 with 32+ char secret enforced in production, `exp`/`sub` required, user re-loaded from DB each request (deactivation takes effect immediately) | `test_unauthenticated_and_tampered_tokens_rejected` |
| 3 | Tampering | Modify another tenant's answers | Every assessment lookup via `get_assessment_for_org`; Semgrep rule bans direct `db.get(Assessment, ...)` | `test_tenant_isolation_*`, Semgrep |
| 4 | Tampering | Alter results after completion | Completed assessments are immutable; result snapshot stored; revisions are new versions | `test_complete_requires_all_answers_then_is_immutable` |
| 5 | Repudiation | Staff deny viewing a lead | Every lead view, status change and assignment is written to `lead_activity_logs` and `audit_logs` | `test_status_workflow_history_and_rbac` |
| 6 | Information disclosure | IDOR across tenants (assessments, reports, assistant, consultations) | 404 for foreign IDs (no existence oracle); client and internal roles are disjoint | `test_tenant_isolation_*` |
| 7 | Information disclosure | Consultants see more than the client agreed | Lead holds only a summary snapshot, created only if the client opted in; raw responses never exposed to internal roles | `test_lead_summary_only_when_shared` |
| 8 | Information disclosure | **AI:** cross-tenant leakage through RAG | Index contains only public regulatory content and control mappings; tenant context is fetched by the caller's `org_id` and never indexed | `test_index_never_contains_tenant_data`, `test_assessment_context_only_for_own_org` |
| 9 | Information disclosure | **AI:** personal data sent into prompts or logs | Input redaction before retrieval or LLM; audit log stores only the redacted question | `test_pii_is_redacted_before_processing` |
| 10 | Tampering | **AI:** direct and indirect prompt injection | Pattern detection with refusal and audit event; LLM prompt treats sources and question as data; no tools or actions available to the model; output citations validated, otherwise fall back to extractive answer | `test_prompt_injection_blocked_and_audited`, `test_llm_output_with_fabricated_citation_falls_back` |
| 11 | Tampering | **AI:** hallucinated legal claims | Answer only from retrieved sources with coverage threshold; refusal when unsupported; expert-review flag on consequential topics; "not legal advice" limitation always shown | `test_unsupported_question_is_refused_not_hallucinated` |
| 12 | Information disclosure | Stored/reflected XSS via org name, notes, report | React escapes output; Jinja autoescape on; report served with `default-src 'none'` CSP; Semgrep bans `dangerouslySetInnerHTML` | `test_report_pdf_and_html_escape` |
| 13 | Denial of service | Abuse of login, assistant, report generation | Login lockout, input length caps (question 600 chars, notes 1000); **gap:** add gateway rate limiting (WAF/API gateway) in production | Open item |
| 14 | Elevation of privilege | Client calls internal endpoints, or consultant self-assigns admin rights | `require_roles` per route; role from DB; internal users created only by CLI or platform_admin | `test_client_cannot_use_internal_endpoints` |
| 15 | Tampering | Supply-chain compromise (deps, images, actions) | Dependabot, Trivy fs+image, Semgrep, Gitleaks, non-root read-only containers, pinned major action versions; **recommend pinning actions by SHA** | `security.yml` |
| 16 | Information disclosure | Secrets in repo or images | Gitleaks on full history, `.env` ignored, compose requires secrets from env, prod refuses default `SECRET_KEY` | Gitleaks, `Settings` validator |
| 17 | Tampering | Regulatory content error causes wrong guidance | Versioned data with source URL, effective date and `review_status`; data-integrity tests; **legal review required before client use** | `test_data_integrity.py` |

## Residual risks and decisions to make before go-live
- Content is `draft_pending_legal_review`. A qualified reviewer must sign off and set `reviewed_by`.
- In-memory login throttling is per process; use Redis or the gateway when running multiple replicas.
- JWT in `sessionStorage` is exposed to XSS. The CSP and escaping reduce that risk; consider `HttpOnly` cookies with CSRF protection or Keycloak/OIDC for enterprise customers.
- Postgres has not been exercised in the authoring environment (SQLite used in tests); run the suite against Postgres in CI before production.
- Key management, backup restore testing and incident response runbooks are operational controls outside this repository.
