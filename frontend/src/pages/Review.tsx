import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import RewriteCard from "../components/RewriteCard";
import { api, ApiError } from "../lib/api";
import {
  LAST_MATCH_KEY,
  type RewriteRecord,
} from "../lib/types";

export default function Review() {
  const matchId = useMemo(() => localStorage.getItem(LAST_MATCH_KEY), []);
  const [rewrites, setRewrites] = useState<RewriteRecord[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!matchId) return;
    setLoading(true);
    api
      .get<RewriteRecord[]>(`/api/rewrite/by-match/${matchId}`)
      .then(setRewrites)
      .catch((e) =>
        setError(
          e instanceof ApiError ? e.message : (e as Error).message || "Load failed"
        )
      )
      .finally(() => setLoading(false));
  }, [matchId]);

  async function generate() {
    if (!matchId) return;
    setGenerating(true);
    setError(null);
    try {
      const res = await api.post<{ rewrites: RewriteRecord[] }>(
        "/api/rewrite/generate",
        { match_id: matchId }
      );
      // Merge: keep decided rewrites from before + freshly-regenerated pending ones
      setRewrites((prev) => {
        const previousDecided = (prev || []).filter((r) => r.status !== "pending");
        return [...previousDecided, ...res.rewrites];
      });
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : (e as Error).message || "Generation failed"
      );
    } finally {
      setGenerating(false);
    }
  }

  function handleUpdate(updated: RewriteRecord) {
    setRewrites((prev) =>
      (prev || []).map((r) => (r.id === updated.id ? updated : r))
    );
  }

  const total = rewrites?.length ?? 0;
  const reviewed = rewrites?.filter((r) => r.status !== "pending").length ?? 0;

  if (!matchId) {
    return (
      <div className="rounded-lg border bg-white p-6">
        <h1 className="text-xl font-semibold">Review rewrites</h1>
        <p className="mt-2 text-slate-600 text-sm">
          No match yet.{" "}
          <Link to="/match" className="text-brand-600 underline">
            Score a resume against a JD first
          </Link>
          .
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Review rewrites</h1>
          <p className="mt-1 text-slate-600 text-sm">
            Accept, reject, or edit each suggestion. Decisions are saved as you
            make them.
          </p>
        </div>
        {total > 0 && (
          <div className="text-sm text-slate-600">
            <span className="font-semibold">
              {reviewed} of {total}
            </span>{" "}
            reviewed
          </div>
        )}
      </section>

      {loading && <div className="text-sm text-slate-500">Loading…</div>}

      {error && (
        <div className="rounded-md bg-rose-50 border border-rose-200 text-rose-700 text-sm p-3">
          {error}
        </div>
      )}

      {rewrites !== null && rewrites.length === 0 && !generating && (
        <section className="rounded-lg border bg-white p-6 text-center">
          <h2 className="font-semibold">No rewrite suggestions yet</h2>
          <p className="mt-1 text-sm text-slate-600">
            Generate suggestions targeting the weak dimensions of your match.
          </p>
          <button
            className="mt-4 px-4 py-2 rounded-md bg-brand-500 text-white text-sm font-medium disabled:opacity-50"
            onClick={generate}
            disabled={generating}
          >
            Generate rewrites
          </button>
        </section>
      )}

      {generating && (
        <div className="rounded-md bg-brand-50 border border-brand-200 text-brand-700 text-sm p-3">
          Claude is drafting rewrite suggestions. 10–25 seconds.
        </div>
      )}

      {rewrites && rewrites.length > 0 && (
        <>
          <div className="flex items-center justify-between">
            <div className="text-xs text-slate-500">
              match id: <code className="font-mono">{matchId}</code>
            </div>
            <button
              className="text-xs text-slate-500 underline disabled:opacity-50"
              onClick={generate}
              disabled={generating}
            >
              {generating ? "generating…" : "regenerate pending"}
            </button>
          </div>
          <div className="space-y-3">
            {rewrites.map((r) => (
              <RewriteCard key={r.id} rewrite={r} onChange={handleUpdate} />
            ))}
          </div>

          {/* Stage 6 will render Export DOCX/PDF buttons here */}
          <section className="rounded-lg border border-dashed bg-slate-50 p-4 text-sm text-slate-600">
            Next: export tailored DOCX / PDF. (Stage 6)
          </section>
        </>
      )}
    </div>
  );
}
