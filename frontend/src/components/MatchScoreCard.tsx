import type { MatchRecord } from "../lib/types";

function scoreColor(pct: number) {
  if (pct >= 80) return "text-emerald-600";
  if (pct >= 60) return "text-amber-600";
  return "text-rose-600";
}

function barColor(pct: number) {
  if (pct >= 80) return "bg-emerald-500";
  if (pct >= 60) return "bg-amber-500";
  return "bg-rose-500";
}

export default function MatchScoreCard({ record }: { record: MatchRecord }) {
  return (
    <section className="rounded-lg border bg-white p-4 space-y-4">
      <header className="flex items-end justify-between gap-4">
        <div>
          <h2 className="font-semibold">Match score</h2>
          <p className="text-xs text-slate-500 font-mono mt-0.5">id: {record.id}</p>
        </div>
        <div className="text-right">
          <div
            className={`text-5xl font-bold tabular-nums ${scoreColor(record.score)}`}
          >
            {record.score.toFixed(0)}
          </div>
          <div className="text-xs text-slate-500">out of 100</div>
        </div>
      </header>

      <ul className="space-y-3">
        {record.dimensions.map((d) => {
          const pctOfMax =
            d.max_points > 0 ? (d.weighted_score / d.max_points) * 100 : 0;
          return (
            <li key={d.key} className="space-y-1">
              <div className="flex items-baseline justify-between gap-4">
                <span className="font-medium text-sm">{d.label}</span>
                <span className="text-xs tabular-nums text-slate-600">
                  {d.weighted_score.toFixed(1)} / {d.max_points}
                </span>
              </div>
              <div className="h-2 bg-slate-100 rounded overflow-hidden">
                <div
                  className={`h-full ${barColor(pctOfMax)} transition-all`}
                  style={{ width: `${Math.min(100, pctOfMax)}%` }}
                />
              </div>
              {d.justification && (
                <p className="text-xs text-slate-600 leading-snug">
                  {d.justification}
                </p>
              )}
              {d.contributing_bullet_ids.length > 0 && (
                <div className="flex flex-wrap gap-1">
                  {d.contributing_bullet_ids.map((id) => (
                    <code
                      key={id}
                      className="text-[10px] bg-slate-100 px-1.5 py-0.5 rounded text-slate-600"
                    >
                      {id}
                    </code>
                  ))}
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
