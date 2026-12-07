import type { AssessmentOut, AssistantAnswer, ControlOut, DocumentOut, LeadDetail, LeadSummary, Questionnaire, Results, TimelineItem, User } from "../types/api";

const BASE = "/api/v1";
const KEY = "dpdpa_token"; // sessionStorage: cleared when the tab closes. The backend authorises every call regardless.

export const tokenStore = {
  get: () => sessionStorage.getItem(KEY),
  set: (t: string) => sessionStorage.setItem(KEY, t),
  clear: () => sessionStorage.removeItem(KEY),
};

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function req<T>(path: string, init: RequestInit = {}, raw = false): Promise<T> {
  const headers = new Headers(init.headers);
  const t = tokenStore.get();
  if (t) headers.set("Authorization", `Bearer ${t}`);
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const res = await fetch(BASE + path, { ...init, headers });
  if (res.status === 401 && t) { tokenStore.clear(); window.dispatchEvent(new Event("auth:expired")); }
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const j = await res.json();
      msg = typeof j.detail === "string" ? j.detail : Array.isArray(j.detail) ? j.detail.map((d: { msg: string }) => d.msg).join("; ") : j.detail?.message ?? msg;
    } catch { /* non-JSON error body */ }
    throw new ApiError(res.status, msg);
  }
  if (raw) return (await res.blob()) as T;
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}
const body = (data: unknown) => ({ body: JSON.stringify(data) });

export const api = {
  register: (d: { organization_name: string; full_name: string; email: string; password: string; industry?: string }) =>
    req<{ access_token: string }>("/auth/register", { method: "POST", ...body(d) }),
  login: (email: string, password: string) => req<{ access_token: string }>("/auth/login", { method: "POST", ...body({ email, password }) }),
  me: () => req<User>("/auth/me"),
  documents: (q: string, type?: string, category?: string) => {
    const p = new URLSearchParams({ q }); if (type) p.set("type", type); if (category) p.set("category", category);
    return req<DocumentOut[]>(`/knowledge/documents?${p}`);
  },
  categories: () => req<string[]>("/knowledge/categories"),
  controls: () => req<ControlOut[]>("/knowledge/controls"),
  timeline: () => req<TimelineItem[]>("/knowledge/timeline"),
  assessments: () => req<AssessmentOut[]>("/assessments"),
  createAssessment: (name: string) => req<AssessmentOut>("/assessments", { method: "POST", ...body({ name }) }),
  cloneAssessment: (id: string) => req<AssessmentOut>(`/assessments/${id}/clone`, { method: "POST" }),
  questionnaire: (id: string) => req<Questionnaire>(`/assessments/${id}/questionnaire`),
  answer: (id: string, qid: string, answer: string | string[], evidence?: string | null, note?: string | null) =>
    req<Questionnaire>(`/assessments/${id}/responses/${qid}`, { method: "PUT", ...body({ answer, evidence: evidence ?? null, note: note || null }) }),
  complete: (id: string) => req<unknown>(`/assessments/${id}/complete`, { method: "POST" }),
  results: (id: string) => req<Results>(`/assessments/${id}/results`),
  report: (id: string, kind: "pdf" | "html") => req<Blob>(`/assessments/${id}/report.${kind}`, {}, true),
  ask: (question: string, assessment_id?: string) => req<AssistantAnswer>("/assistant/ask", { method: "POST", ...body({ question, assessment_id: assessment_id || null }) }),
  submitConsultation: (d: Record<string, unknown>) => req<{ lead_id: string }>("/consultations", { method: "POST", ...body(d) }),
  myConsultations: () => req<{ lead_id: string; status: string; created_at: string }[]>("/consultations"),
  leads: (status?: string) => req<LeadSummary[]>(`/internal/leads${status ? `?status=${status}` : ""}`),
  lead: (id: string) => req<LeadDetail>(`/internal/leads/${id}`),
  setLeadStatus: (id: string, status: string) => req<unknown>(`/internal/leads/${id}/status`, { method: "PATCH", ...body({ status }) }),
  addLeadNote: (id: string, note: string) => req<unknown>(`/internal/leads/${id}/notes`, { method: "POST", ...body({ note }) }),
};

export function openBlob(blob: Blob, filename?: string) {
  const url = URL.createObjectURL(blob);
  if (filename) { const a = document.createElement("a"); a.href = url; a.download = filename; a.click(); }
  else window.open(url, "_blank", "noopener");
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
