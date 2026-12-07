import type { DocumentOut } from "../types/api";

export function EffectiveBadge({ date }: { date: string | null }) {
  if (!date) return <span className="badge muted">Non-statutory guidance</span>;
  const days = Math.ceil((new Date(date).getTime() - Date.now()) / 86_400_000);
  return days <= 0
    ? <span className="badge ok">In force since {date}</span>
    : <span className="badge warn">Commences {date} ({days} days)</span>;
}

export default function DocumentCard({ doc }: { doc: DocumentOut }) {
  return (
    <article className="card">
      <header className="row">
        <span className="tag">{doc.section_reference}</span>
        <span className="muted">{doc.document_type}</span>
        <EffectiveBadge date={doc.effective_date} />
      </header>
      <h3>{doc.title}</h3>
      <p>{doc.content}</p>
      {doc.practical_note && <p className="practical"><b>In practice:</b> {doc.practical_note}</p>}
      <footer className="row muted small">
        <span>{doc.category}</span>
        {doc.review_status !== "reviewed" && doc.document_type !== "Platform Guidance" && <span className="badge muted">Pending legal review</span>}
        {/^https?:\/\//.test(doc.source_url) && <a href={doc.source_url} target="_blank" rel="noopener noreferrer">Primary source</a>}
      </footer>
    </article>
  );
}
