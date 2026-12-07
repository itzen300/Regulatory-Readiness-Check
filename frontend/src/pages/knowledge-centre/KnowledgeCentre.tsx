import { useEffect, useState } from "react";
import DocumentCard from "../../components/DocumentCard";
import { api } from "../../services/api";
import type { ControlOut, DocumentOut, TimelineItem } from "../../types/api";

export default function KnowledgeCentre() {
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [type, setType] = useState("");
  const [docs, setDocs] = useState<DocumentOut[]>([]);
  const [cats, setCats] = useState<string[]>([]);
  const [controls, setControls] = useState<ControlOut[]>([]);
  const [timeline, setTimeline] = useState<TimelineItem[]>([]);
  const [tab, setTab] = useState<"library" | "controls">("library");
  const [err, setErr] = useState("");

  useEffect(() => { api.categories().then(setCats).catch(() => {}); api.timeline().then(setTimeline).catch(() => {}); api.controls().then(setControls).catch(() => {}); }, []);
  useEffect(() => {
    const t = setTimeout(() => api.documents(q, type || undefined, category || undefined).then(setDocs).catch((e) => setErr(e.message)), 200);
    return () => clearTimeout(t);
  }, [q, type, category]);

  return (
    <section>
      <h1>Compliance Knowledge Centre</h1>
      <p className="muted">Plain-language explanations of the DPDP Act, 2023 and DPDP Rules, 2025, each with its legal reference and commencement date. Always confirm against the primary source.</p>
      <div className="timeline">
        {timeline.map((t) => (
          <div key={t.date} className={`phase ${t.in_force ? "done" : ""}`}>
            <b>{t.date}</b>
            <span>{t.in_force ? "In force" : `${t.days_remaining} days to go`}</span>
            <small>{t.description}</small>
          </div>
        ))}
      </div>
      <div className="tabs">
        <button className={tab === "library" ? "active" : ""} onClick={() => setTab("library")}>Legal library</button>
        <button className={tab === "controls" ? "active" : ""} onClick={() => setTab("controls")}>Control mappings ({controls.length})</button>
      </div>
      {tab === "library" ? (
        <>
          <div className="row filters">
            <input type="search" aria-label="Search the library" placeholder="Search, e.g. breach, consent, retention, 72 hours" value={q} onChange={(e) => setQ(e.target.value)} />
            <select aria-label="Category" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="">All categories</option>{cats.map((c) => <option key={c}>{c}</option>)}
            </select>
            <select aria-label="Document type" value={type} onChange={(e) => setType(e.target.value)}>
              <option value="">All types</option><option>Act</option><option>Rule</option><option>Platform Guidance</option>
            </select>
          </div>
          {err && <p className="error">{err}</p>}
          <p className="muted small">{docs.length} result(s)</p>
          <div className="grid">{docs.map((d) => <DocumentCard key={d.document_id} doc={d} />)}</div>
        </>
      ) : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>ID</th><th>Control</th><th>Legal reference</th><th>Basis</th><th>Effective</th></tr></thead>
            <tbody>{controls.map((c) => (
              <tr key={c.control_id}><td>{c.control_id}</td><td><b>{c.title}</b><br /><small>{c.requirement}</small></td>
                <td>{c.legal_refs.join(", ")}</td><td>{c.basis.replace("_", " ")}</td><td>{c.effective_date}</td></tr>
            ))}</tbody>
          </table>
          <p className="muted small">Mappings are working interpretations pending legal review, not a complete legal analysis. "Good practice" controls are not statutory requirements.</p>
        </div>
      )}
    </section>
  );
}
