import { useEffect, useState, type FormEvent } from "react";
import { useAuth } from "../../auth";
import { api } from "../../services/api";
import type { AssessmentOut } from "../../types/api";

const AREAS: [string, string][] = [["gap_remediation", "Gap remediation"], ["policy_drafting", "Policy and notice drafting"], ["consent_management", "Consent management"],
  ["breach_readiness", "Breach response readiness"], ["security_controls", "Security safeguards (Rule 6)"], ["vendor_contracts", "Vendor contracts"], ["training", "Training"], ["audit_prep", "Audit preparation"]];

export default function Consultation() {
  const { user } = useAuth();
  const [done, setDone] = useState(false);
  const [err, setErr] = useState("");
  const [assessments, setAssessments] = useState<AssessmentOut[]>([]);
  const [past, setPast] = useState<{ lead_id: string; status: string; created_at: string }[]>([]);
  const [f, setF] = useState({ organization_name: "", contact_name: user?.full_name ?? "", business_email: user?.email ?? "", assessment_id: "", assistance_areas: [] as string[],
    preferred_contact: "email", message: "", consent_to_share: false, share_assessment_summary: false });
  useEffect(() => { api.assessments().then((a) => setAssessments(a.filter((x) => x.status === "completed"))).catch(() => {}); api.myConsultations().then(setPast).catch(() => {}); }, [done]);
  const toggle = (v: string) => setF({ ...f, assistance_areas: f.assistance_areas.includes(v) ? f.assistance_areas.filter((x) => x !== v) : [...f.assistance_areas, v] });

  async function submit(e: FormEvent) {
    e.preventDefault(); setErr("");
    try { await api.submitConsultation({ ...f, organization_name: f.organization_name || null, assessment_id: f.assessment_id || null, message: f.message || null }); setDone(true); }
    catch (x) { setErr((x as Error).message); }
  }
  if (done) return <section className="narrow"><h1>Request received</h1><p>Our team will contact you using your preferred method. Only what you chose to share is visible to us.</p><button onClick={() => setDone(false)}>Submit another</button></section>;
  return (
    <section className="narrow">
      <h1>Request professional assistance</h1>
      <p className="muted">Voluntary. Nothing is shared with our consultants until you submit this form.</p>
      <form onSubmit={submit} className="stack">
        <label>Organisation name (optional, defaults to your registered name)<input value={f.organization_name} onChange={(e) => setF({ ...f, organization_name: e.target.value })} /></label>
        <label>Contact person<input required minLength={2} value={f.contact_name} onChange={(e) => setF({ ...f, contact_name: e.target.value })} /></label>
        <label>Business email<input required type="email" value={f.business_email} onChange={(e) => setF({ ...f, business_email: e.target.value })} /></label>
        <label>Assessment reference<select value={f.assessment_id} onChange={(e) => setF({ ...f, assessment_id: e.target.value })}><option value="">None</option>{assessments.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
        <fieldset><legend>Where do you need help?</legend>{AREAS.map(([v, l]) => <label key={v} className="check"><input type="checkbox" checked={f.assistance_areas.includes(v)} onChange={() => toggle(v)} /> {l}</label>)}</fieldset>
        <label>Preferred contact method<select value={f.preferred_contact} onChange={(e) => setF({ ...f, preferred_contact: e.target.value })}><option value="email">Email</option><option value="phone">Phone</option><option value="video_call">Video call</option></select></label>
        <label>Message (optional, no personal data)<textarea maxLength={1500} value={f.message} onChange={(e) => setF({ ...f, message: e.target.value })} /></label>
        <label className="check"><input type="checkbox" disabled={!f.assessment_id} checked={f.share_assessment_summary} onChange={(e) => setF({ ...f, share_assessment_summary: e.target.checked })} /> Also share a high-level summary of my assessment (readiness index, gap counts, top gap titles). Detailed answers are never shared.</label>
        <label className="check"><input type="checkbox" required checked={f.consent_to_share} onChange={(e) => setF({ ...f, consent_to_share: e.target.checked })} /> I consent to sharing the information above with the company's team so they can contact me. I can withdraw this consent by writing to the contact in the privacy notice.</label>
        {err && <p className="error" role="alert">{err}</p>}
        <button className="primary" disabled={!f.assistance_areas.length || !f.consent_to_share}>Submit request</button>
      </form>
      {past.length > 0 && <><h2>Your requests</h2><ul>{past.map((p) => <li key={p.lead_id}>{new Date(p.created_at).toLocaleDateString()}: <span className="badge muted">{p.status.replace("_", " ")}</span></li>)}</ul></>}
    </section>
  );
}
