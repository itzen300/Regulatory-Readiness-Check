import { Fragment, useEffect, useState, type FormEvent } from "react";
import { api } from "../../services/api";
import type { AssessmentOut, AssistantAnswer } from "../../types/api";

interface Turn { q: string; a: AssistantAnswer }

function renderAnswer(text: string) {
  // Render the limited markdown we emit (bold headings, list items) without HTML injection: React escapes text.
  return text.split("\n").map((line, i) => {
    const bold = line.match(/^\*\*(.+)\*\*$/);
    if (bold) return <h4 key={i}>{bold[1]}</h4>;
    if (line.startsWith("- ")) return <p key={i} className="li">{line.slice(2)}</p>;
    return line.trim() ? <p key={i}>{line}</p> : <Fragment key={i} />;
  });
}

export default function Assistant() {
  const [q, setQ] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [assessments, setAssessments] = useState<AssessmentOut[]>([]);
  const [aid, setAid] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => { api.assessments().then(setAssessments).catch(() => {}); }, []);

  async function ask(e: FormEvent) {
    e.preventDefault(); if (!q.trim()) return;
    setBusy(true); setErr("");
    try { const a = await api.ask(q, aid || undefined); setTurns([{ q, a }, ...turns]); setQ(""); } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }
  return (
    <section>
      <h1>DPDPA assistant</h1>
      <p className="muted">Answers come only from the platform's reviewed library and are cited. If the library cannot support an answer, the assistant says so. Do not paste personal data.</p>
      <form onSubmit={ask} className="stack">
        <textarea aria-label="Your question" maxLength={600} placeholder="e.g. What does reasonable security safeguards mean for my organisation?" value={q} onChange={(e) => setQ(e.target.value)} />
        <div className="row">
          <select aria-label="Use an assessment for context" value={aid} onChange={(e) => setAid(e.target.value)}>
            <option value="">General answer (no assessment context)</option>
            {assessments.map((a) => <option key={a.id} value={a.id}>Use my assessment: {a.name}</option>)}
          </select>
          <button className="primary" disabled={busy}>{busy ? "Searching sources..." : "Ask"}</button>
        </div>
      </form>
      {err && <p className="error">{err}</p>}
      {turns.map((t, i) => (
        <article key={i} className="card">
          <p><b>You asked:</b> {t.q}</p>
          {t.a.redacted_types.length > 0 && <p className="callout">Personal identifiers ({t.a.redacted_types.join(", ")}) were removed from your question before processing.</p>}
          <div className={t.a.refused ? "refused" : ""}>{renderAnswer(t.a.answer)}</div>
          {t.a.needs_expert_review && <p className="callout warn"><b>Expert review recommended.</b> {t.a.review_reasons.join(" ")}</p>}
          {t.a.citations.length > 0 && <details open><summary>Sources ({t.a.citations.length})</summary>
            <ul>{t.a.citations.map((c) => <li key={c.id}><b>[{c.id}]</b> {c.label} <span className="muted small">({c.type}{c.effective_date ? `, effective ${c.effective_date}` : ""})</span>{c.source_url && /^https?:\/\//.test(c.source_url) && <> <a href={c.source_url} target="_blank" rel="noopener noreferrer">source</a></>}</li>)}</ul></details>}
          <p className="muted small">{t.a.limitations}</p>
        </article>
      ))}
    </section>
  );
}
