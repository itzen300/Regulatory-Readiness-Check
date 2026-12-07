import { Fragment, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, openBlob } from "../../services/api";
import type { ControlResult, Results } from "../../types/api";

const ORDER: Record<string, number> = { critical: 0, high: 1, medium: 2, low: 3 };

export default function GapAnalysis() {
  const { id = "" } = useParams();
  const [res, setRes] = useState<Results | null>(null);
  const [filter, setFilter] = useState("all");
  const [open, setOpen] = useState<string | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api.results(id).then(setRes).catch((e) => setErr(e.message)); }, [id]);

  const rows = useMemo(() => {
    const list = (res?.controls ?? []).filter((c) => c.applicable);
    const f = filter === "all" ? list : list.filter((c) => (filter === "gaps" ? ["potential_gap", "needs_assessment", "partially_implemented", "partially_implemented_no_evidence"].includes(c.status) : c.priority === filter));
    return [...f].sort((a, b) => (ORDER[a.priority ?? "low"] - ORDER[b.priority ?? "low"]) || (b.risk_score ?? 0) - (a.risk_score ?? 0));
  }, [res, filter]);

  async function download(kind: "pdf" | "html") {
    try { const b = await api.report(id, kind); openBlob(b, kind === "pdf" ? "privacy-readiness-report.pdf" : undefined); } catch (x) { setErr((x as Error).message); }
  }
  if (!res) return <p>{err || "Loading..."}</p>;
  const s = res.summary;
  return (
    <section>
      <p><Link to="/assessments">All assessments</Link></p>
      <h1>Gap analysis {res.preliminary && <span className="badge warn">Preliminary: assessment not completed</span>}</h1>
      <div className="kpis">
        <div><b>{s.controls_assessed}</b>Controls assessed</div>
        <div className="bad"><b>{s.potential_gaps}</b>Potential gaps</div>
        <div className="warn"><b>{s.needs_assessment}</b>Need further assessment</div>
        <div className="ok"><b>{s.declared_implemented}</b>Declared implemented</div>
        <div><b>{s.readiness_index ?? "n/a"}</b>Readiness index</div>
      </div>
      <p className="muted small">{s.readiness_note} {s.declared_without_documentation > 0 && `${s.declared_without_documentation} control(s) are declared implemented but not evidenced.`}</p>
      <div className="row">
        <button className="primary" onClick={() => download("pdf")}>Download PDF report</button>
        <button onClick={() => download("html")}>Open HTML report</button>
        <Link className="btn" to="/consultation">Request professional help</Link>
        <Link className="btn" to="/assistant">Ask the AI assistant</Link>
      </div>
      {err && <p className="error">{err}</p>}
      <div className="row filters">
        {["all", "gaps", "critical", "high", "medium", "low"].map((f) => <button key={f} className={filter === f ? "active" : ""} onClick={() => setFilter(f)}>{f}</button>)}
      </div>
      <div className="table-wrap"><table>
        <thead><tr><th>Control</th><th>Legal ref.</th><th>Position</th><th>Risk (L×I)</th><th>Priority</th><th>Commences</th></tr></thead>
        <tbody>{rows.map((c: ControlResult) => (
          <Fragment key={c.control_id}>
            <tr onClick={() => setOpen(open === c.control_id ? null : c.control_id)} className="clickable">
              <td><b>{c.control_id}</b> {c.title}</td><td>{c.legal_refs.join(", ")}</td><td>{c.status_label}</td>
              <td>{c.risk_score ?? "-"} {c.likelihood && `(${c.likelihood}×${c.impact})`}</td>
              <td><span className={`badge p-${c.priority}`}>{c.priority}</span></td><td>{c.effective_date}</td>
            </tr>
            {open === c.control_id && <tr className="detail"><td colSpan={6}>
              {c.recommendation && <p><b>Recommendation:</b> {c.recommendation} <span className="muted">(owner: {c.owner}; target by {c.target_by})</span></p>}
              {c.follow_up && <p><b>Follow-up:</b> {c.follow_up}</p>}
              <p><b>Evidence to keep:</b> {c.evidence_examples.join("; ")}</p>
              <p className="muted small"><b>Reasoning trace:</b> {c.trace.rule}. {c.trace.legal_status}.</p>
            </td></tr>}
          </Fragment>
        ))}</tbody>
      </table></div>
      <p className="muted small">Risk scores are illustrative internal scores (likelihood × impact), not statutory DPDPA ratings. Legal applicability, implementation and risk are assessed separately.</p>
    </section>
  );
}
