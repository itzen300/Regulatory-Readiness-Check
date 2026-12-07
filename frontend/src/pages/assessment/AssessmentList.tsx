import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../../services/api";
import type { AssessmentOut } from "../../types/api";

export default function AssessmentList() {
  const [items, setItems] = useState<AssessmentOut[]>([]);
  const [name, setName] = useState("");
  const [err, setErr] = useState("");
  const nav = useNavigate();
  useEffect(() => { api.assessments().then(setItems).catch((e) => setErr(e.message)); }, []);

  async function create(e: FormEvent) {
    e.preventDefault();
    try { const a = await api.createAssessment(name || "Privacy readiness assessment"); nav(`/assessments/${a.id}`); } catch (x) { setErr((x as Error).message); }
  }
  async function revise(id: string) {
    try { const a = await api.cloneAssessment(id); nav(`/assessments/${a.id}`); } catch (x) { setErr((x as Error).message); }
  }
  return (
    <section>
      <h1>Readiness assessments</h1>
      <p className="muted">Answer a short, adaptive questionnaire. Describe your practices only. Never enter personal data.</p>
      <form onSubmit={create} className="row"><input aria-label="Assessment name" placeholder="Assessment name (e.g. Q1 2027 baseline)" value={name} onChange={(e) => setName(e.target.value)} /><button className="primary">Start new assessment</button></form>
      {err && <p className="error">{err}</p>}
      <table><thead><tr><th>Name</th><th>Status</th><th>As of</th><th></th></tr></thead>
        <tbody>{items.map((a) => (
          <tr key={a.id}><td>{a.name}</td><td><span className={`badge ${a.status === "completed" ? "ok" : "muted"}`}>{a.status.replace("_", " ")}</span></td><td>{a.as_of_date}</td>
            <td className="row">
              {a.status !== "completed" ? <Link to={`/assessments/${a.id}`}>Continue</Link> : <><Link to={`/assessments/${a.id}/results`}>View results</Link><button className="link" onClick={() => revise(a.id)}>Revise</button></>}
            </td></tr>))}
          {!items.length && <tr><td colSpan={4} className="muted">No assessments yet.</td></tr>}</tbody></table>
    </section>
  );
}
