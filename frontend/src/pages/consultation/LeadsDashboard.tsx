import { useCallback, useEffect, useState } from "react";
import { api } from "../../services/api";
import type { LeadDetail, LeadSummary } from "../../types/api";

const STATUSES = ["new", "contacted", "qualified", "proposal_sent", "won", "lost"];

export default function LeadsDashboard() {
  const [leads, setLeads] = useState<LeadSummary[]>([]);
  const [status, setStatus] = useState("");
  const [sel, setSel] = useState<LeadDetail | null>(null);
  const [note, setNote] = useState("");
  const [err, setErr] = useState("");
  const refresh = useCallback(() => api.leads(status || undefined).then(setLeads).catch((e) => setErr(e.message)), [status]);
  useEffect(() => { void refresh(); }, [refresh]);

  async function open(id: string) { try { setSel(await api.lead(id)); } catch (x) { setErr((x as Error).message); } }
  async function move(s: string) { if (!sel) return; await api.setLeadStatus(sel.id, s); await open(sel.id); void refresh(); }
  async function addNote() { if (!sel || !note.trim()) return; await api.addLeadNote(sel.id, note); setNote(""); await open(sel.id); }

  return (
    <section>
      <h1>Business engagement: leads</h1>
      <p className="muted">Consultants see only what each client chose to share. Every view of a lead is logged.</p>
      <div className="row filters"><select aria-label="Filter by status" value={status} onChange={(e) => setStatus(e.target.value)}><option value="">All statuses</option>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select></div>
      {err && <p className="error">{err}</p>}
      <div className="split">
        <table><thead><tr><th>Organisation</th><th>Needs</th><th>Status</th><th>Received</th></tr></thead>
          <tbody>{leads.map((l) => <tr key={l.id} className="clickable" onClick={() => open(l.id)}><td>{l.organization_name}</td><td>{l.assistance_areas.join(", ")}</td><td><span className="badge muted">{l.status.replace("_", " ")}</span></td><td>{new Date(l.created_at).toLocaleDateString()}</td></tr>)}
            {!leads.length && <tr><td colSpan={4} className="muted">No leads.</td></tr>}</tbody></table>
        {sel && <aside className="card">
          <h3>{sel.organization_name}</h3>
          <p>{sel.contact_name} · {sel.business_email} · prefers {sel.preferred_contact.replace("_", " ")}</p>
          {sel.message && <p>{sel.message}</p>}
          {sel.assessment_summary ? <div className="callout"><b>Shared assessment summary</b><br />Readiness index {sel.assessment_summary.readiness_index ?? "n/a"}, {sel.assessment_summary.potential_gaps} potential gaps, {sel.assessment_summary.needs_assessment} need review.<br />Top gaps: {sel.assessment_summary.top_gap_titles.join("; ") || "none"}</div>
            : <p className="muted small">The client did not share assessment information.</p>}
          <label>Status<select value={sel.status} onChange={(e) => move(e.target.value)}>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select></label>
          <h4>Activity</h4>
          <ul className="small">{sel.activity.map((a, i) => <li key={i}>{new Date(a.at).toLocaleString()}: {a.action}{a.detail ? ` - ${a.detail}` : ""}</li>)}</ul>
          <div className="row"><input aria-label="Add a note" value={note} maxLength={1500} onChange={(e) => setNote(e.target.value)} placeholder="Add a note (no personal data)" /><button onClick={addNote}>Add</button></div>
        </aside>}
      </div>
    </section>
  );
}
