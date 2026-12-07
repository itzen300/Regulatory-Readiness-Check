// Mirrors backend Pydantic schemas.
export interface DocumentOut {
  document_id: string; document_name: string; document_type: string; section_reference: string; title: string;
  category: string; content: string; practical_note: string; keywords: string[]; source_url: string;
  publication_date: string | null; effective_date: string | null; version: string; review_status: string;
}
export interface ControlOut {
  control_id: string; title: string; domain: string; legal_refs: string[]; basis: string; requirement: string;
  effective_date: string; impact: number; evidence_examples: string[]; remediation: string; phase: string; owner_suggestion: string;
}
export interface TimelineItem { date: string; description: string; in_force: boolean; days_remaining: number }
export interface User { id: string; email: string; full_name: string; role: string; org_id: string | null }
export interface AssessmentOut {
  id: string; name: string; status: string; as_of_date: string; questionnaire_version: string; created_at: string; completed_at: string | null;
}
export interface Question {
  id: string; kind: "profile" | "control"; section: string; text: string; help: string; type: "single" | "multi" | "control";
  options: [string, string][]; control_id: string | null; answer: string | string[] | null; evidence: string | null; note: string | null;
}
export interface Scope { act_applicability: string; role: string; sdf_indicator: string; reasons: string[] }
export interface Questionnaire {
  assessment_id: string; status: string; profile_complete: boolean; scope: Scope | null; questions: Question[]; answered: number; total: number;
}
export interface ControlResult {
  control_id: string; title: string; domain: string; legal_refs: string[]; applicable: boolean; status: string; status_label: string;
  likelihood: number | null; impact: number; risk_score: number | null; priority: string | null; effective_date: string; in_force: boolean;
  days_to_effective: number; recommendation: string | null; follow_up: string | null; target_by: string | null; owner: string;
  evidence: string | null; evidence_examples: string[]; trace: { rule: string; legal_status?: string };
}
export interface Results {
  status: string; preliminary: boolean; as_of: string; scope: Scope;
  summary: {
    controls_total: number; controls_applicable: number; controls_assessed: number; potential_gaps: number; partial: number;
    needs_assessment: number; declared_implemented: number; declared_without_documentation: number; readiness_index: number | null;
    priority_counts: Record<string, number>; readiness_note: string;
  };
  controls: ControlResult[]; actions: string[];
}
export interface Citation { id: string; label: string; type: string; source_url: string | null; effective_date: string | null }
export interface AssistantAnswer {
  answer: string; citations: Citation[]; refused: boolean; refusal_reason: string | null; needs_expert_review: boolean;
  review_reasons: string[]; redacted_types: string[]; used_assessment_context: boolean; limitations: string; mode: string;
}
export interface LeadSummary {
  id: string; status: string; created_at: string; organization_name: string; industry: string | null; assistance_areas: string[];
  preferred_contact: string; shares_assessment_summary: boolean; assigned_to: string | null;
}
export interface LeadDetail extends LeadSummary {
  contact_name: string; business_email: string; message: string | null; assessment_reference: string | null;
  assessment_summary: null | { readiness_index: number | null; potential_gaps: number; needs_assessment: number; top_gap_titles: string[]; act_applicability: string; priority_counts: Record<string, number> };
  history: { from: string | null; to: string; at: string }[]; activity: { action: string; detail: string | null; at: string }[];
}
