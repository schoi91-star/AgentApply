import type { JDRecord } from "../lib/types";

function Chips({ items, tone = "slate" }: { items: string[]; tone?: "slate" | "brand" | "amber" }) {
  if (items.length === 0)
    return <div className="text-xs text-slate-400 italic">(none)</div>;
  const base =
    tone === "brand"
      ? "bg-brand-500/10 text-brand-400 border-brand-700"
      : tone === "amber"
        ? "bg-amber-950/30 text-amber-300 border-amber-800"
        : "bg-slate-700 text-slate-200 border-slate-700";
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((t, i) => (
        <span
          key={`${t}-${i}`}
          className={`text-xs px-2 py-0.5 rounded border ${base}`}
        >
          {t}
        </span>
      ))}
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-1.5">
        {title}
      </h3>
      {children}
    </div>
  );
}

export default function JDAnalysis({ record }: { record: JDRecord }) {
  const s = record.structured;
  return (
    <section className="rounded-lg border bg-slate-800 p-4 space-y-4">
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h2 className="font-semibold">
            {s.role_title || "Untitled role"}
            {s.company_name && (
              <span className="text-slate-400 font-normal"> · {s.company_name}</span>
            )}
          </h2>
          <p className="text-xs text-slate-400 font-mono mt-0.5">id: {record.id}</p>
        </div>
        {s.seniority_level && (
          <span className="text-xs bg-slate-700 text-slate-200 px-2 py-0.5 rounded">
            seniority: {s.seniority_level}
          </span>
        )}
      </header>

      <Section title="Required">
        <Chips items={s.required_skills} tone="brand" />
      </Section>

      <Section title="Preferred">
        <Chips items={s.preferred_skills} tone="amber" />
      </Section>

      <Section title="Responsibilities">
        {s.responsibilities.length === 0 ? (
          <div className="text-xs text-slate-400 italic">(none)</div>
        ) : (
          <ul className="list-disc list-inside text-sm space-y-1">
            {s.responsibilities.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        )}
      </Section>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Section title="Domain tags">
          <Chips items={s.domain_tags} />
        </Section>
        <Section title="ATS keywords">
          <Chips items={s.keywords_for_ats} />
        </Section>
      </div>
    </section>
  );
}
