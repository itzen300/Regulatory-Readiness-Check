import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../../services/api";
import type { Question, Questionnaire } from "../../types/api";

const ACT_LABEL: Record<string, string> = {
  likely_applies: "The Act likely applies to you", likely_not_in_scope: "The Act may not apply to you",
  needs_legal_review: "Applicability needs confirmation",
};

function QuestionCard({ q, onSave, disabled }: { q: Question; onSave: (a: string | string[], ev?: string | null, note?: string | null) => void; disabled: boolean }) {
  const [note, setNote] = useState(q.note ?? "");
  const isControl = q.kind === "control";
  const multi = q.type === "multi";
  const selected = (q.answer ?? (multi ? [] : null)) as string | string[] | null;
  const needsEvidence = isControl && (q.answer === "implemented" || q.answer === "partial");

  const pick = (v: string) => {
    if (multi) { const cur = (selected as string[]) ?? []; onSave(cur.includes(v) ? cur.filter((x) => x !== v) : [...cur, v]); }
    else onSave(v, v === "implemented" || v === "partial" ? q.evidence : null, note);
  };
  return (
    <fieldset className="card question" disabled={disabled}>
      <legend><span className="tag">{q.control_id ?? q.id}</span> {q.text}</legend>
      {q.help && <p className="muted small">{q.help}</p>}
      <div className="options">
        {q.options.map(([v, label]) => (
          <label key={v} className={`opt ${(multi ? ((selected as string[]) ?? []).includes(v) : selected === v) ? "on" : ""}`}>
            <input type={multi ? "checkbox" : "radio"} name={q.id} checked={multi ? ((selected as string[]) ?? []).includes(v) : selected === v} onChange={() => pick(v)} />
            {label}
          </label>
        ))}
      </div>
      {needsEvidence && (
        <label className="small">Evidence you could show
          <select value={q.evidence ?? ""} onChange={(e) => onSave(q.answer as string, e.target.value || null, note)}>
            <option value="">Select evidence level</option>
            <option value="documented">Documented and available</option><option value="informal">Practised but not documented</option><option value="none">No evidence available</option>
          </select>
        </label>
      )}
      {isControl && q.answer && (
        <label className="small">Notes (optional, no personal data)
          <textarea maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} onBlur={() => note !== (q.note ?? "") && onSave(q.answer as string, q.evidence, note)} />
        </label>
      )}
    </fieldset>
  );
}

export default function Wizard() {
  const { id = "" } = useParams();
  const nav = useNavigate();
  const [qn, setQn] = useState<Questionnaire | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => api.questionnaire(id).then(setQn).catch((e) => setErr(e.message)), [id]);
  useEffect(() => { void load(); }, [load]);

  const sections = useMemo(() => {
    const m = new Map<string, Question[]>();
    qn?.questions.forEach((q) => m.set(q.section, [...(m.get(q.section) ?? []), q]));
    return [...m.entries()];
  }, [qn]);

  async function save(q: Question, a: string | string[], ev?: string | null, note?: string | null) {
    setErr("");
    try { setQn(await api.answer(id, q.id, a, ev, note)); } catch (x) { setErr((x as Error).message); }
  }
  async function finish() {
    setBusy(true);
    try { await api.complete(id); nav(`/assessments/${id}/results`); } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }
  if (!qn) return <p>{err || "Loading..."}</p>;
  const done = qn.status === "completed";
  const pct = qn.total ? Math.round((100 * qn.answered) / qn.total) : 0;
  return (
    <section>
      <p><Link to="/assessments">All assessments</Link></p>
      <h1>Assessment</h1>
      <div className="progress" aria-label={`${pct}% answered`}><div style={{ width: `${pct}%` }} /></div>
      <p className="muted small">{qn.answered} of {qn.total} questions answered. {!qn.profile_complete && "Complete the profile questions to unlock the control questions."}</p>
      {qn.scope && (
        <div className={`callout ${qn.scope.act_applicability}`}>
          <b>{ACT_LABEL[qn.scope.act_applicability]}</b> (preliminary, not a legal determination)
          <ul>{qn.scope.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
        </div>
      )}
      {done && <p className="callout">This assessment is completed and read-only. <Link to={`/assessments/${id}/results`}>View results</Link></p>}
      {err && <p className="error" role="alert">{err}</p>}
      {sections.map(([name, qs]) => (
        <div key={name}><h2>{name}</h2>{qs.map((q) => <QuestionCard key={q.id + (q.answer ?? "")} q={q} disabled={done} onSave={(a, ev, note) => save(q, a, ev, note)} />)}</div>
      ))}
      {!done && <button className="primary" disabled={busy || qn.answered < qn.total || !qn.profile_complete} onClick={finish}>
        {busy ? "Analysing..." : "Complete and run gap analysis"}</button>}
    </section>
  );
}
