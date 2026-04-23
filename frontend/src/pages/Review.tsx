import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import RewriteCard from "../components/RewriteCard";
import { api, ApiError } from "../lib/api";
import {
  LAST_MATCH_KEY,
  type MatchRecord,
  type RewriteRecord,
} from "../lib/types";

export default function Review() {
  const matchId = useMemo(() => localStorage.getItem(LAST_MATCH_KEY), []);
  const [match, setMatch] = useState<MatchRecord | null>(null);
  const [rewrites, setRewrites] = useState<RewriteRecord[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [exporting, setExporting] = useState<null | "docx" | "pdf">(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!matchId) return;
    setLoading(true);
    Promise.all([
      api.get<MatchRecord>(`/api/match/${matchId}`),
      api.get<RewriteRecord[]>(`/api/rewrite/by-match/${matchId}`),
    ])
      .then(([m, rws]) => {
        setMatch(m);
        setRewrites(rws);
      })
      .catch((e) =>
        setError(
          e instanceof ApiError ? e.message : (e as Error).message || "Load failed"
        )
      )
      .finally(() => setLoading(false));
  }, [matchId]);

  async function exportFile(kind: "docx" | "pdf") {
    if (!matchId || !match) return;
    setError(null);
    setExporting(kind);
    try {
      await api.download(
        `/api/export/${kind}`,
        { resume_id: match.resume_id, match_id: matchId },
        `resume_tailored.${kind}`
      );
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : (e as Error).message || "Export failed"
      );
    } finally {
      setExporting(null);
    }
  }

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
      <div className="rounded-lg border bg-slate-800 p-6">
        <h1 className="text-xl font-semibold">Review rewrites</h1>
        <p className="mt-2 text-slate-300 text-sm">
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
          <p className="mt-1 text-slate-300 text-sm">
            Accept, reject, or edit each suggestion. Decisions are saved as you
            make them.
          </p>
        </div>
        {total > 0 && (
          <div className="text-sm text-slate-300">
            <span className="font-semibold">
              {reviewed} of {total}
            </span>{" "}
            reviewed
          </div>
        )}
      </section>

      {loading && <div className="text-sm text-slate-400">Loading…</div>}

      {error && (
        <div className="rounded-md bg-rose-950/40 border border-rose-800 text-rose-300 text-sm p-3">
          {error}
        </div>
      )}

      {rewrites !== null && rewrites.length === 0 && !generating && (
        <section className="rounded-lg border bg-slate-800 p-6 text-center">
          <h2 className="font-semibold">No rewrite suggestions yet</h2>
          <p className="mt-1 text-sm text-slate-300">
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
        <div className="rounded-md bg-brand-500/10 border border-brand-700 text-brand-400 text-sm p-3">
          Claude is drafting rewrite suggestions. 10–25 seconds.
        </div>
      )}

      {rewrites && rewrites.length > 0 && (
        <>
          <div className="flex items-center justify-between">
            <div className="text-xs text-slate-400">
              match id: <code className="font-mono">{matchId}</code>
            </div>
            <button
              className="text-xs text-slate-400 underline disabled:opacity-50"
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

          <section className="rounded-lg border bg-slate-800 p-4 space-y-2">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h2 className="font-semibold text-sm">Export tailored resume</h2>
                <p className="text-xs text-slate-400 mt-1">
                  Applies accepted and edited rewrites to your resume and
                  renders a clean single-column document.
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  className="px-3 py-1.5 rounded-md border text-sm disabled:opacity-50"
                  onClick={() => exportFile("docx")}
                  disabled={reviewed === 0 || exporting !== null}
                  title={
                    reviewed === 0
                      ? "Review at least one rewrite first"
                      : undefined
                  }
                >
                  {exporting === "docx" ? "Building…" : "Download DOCX"}
                </button>
                <button
                  className="px-3 py-1.5 rounded-md bg-brand-500 text-white text-sm disabled:opacity-50"
                  onClick={() => exportFile("pdf")}
                  disabled={reviewed === 0 || exporting !== null}
                  title={
                    reviewed === 0
                      ? "Review at least one rewrite first"
                      : undefined
                  }
                >
                  {exporting === "pdf" ? "Building…" : "Download PDF"}
                </button>
              </div>
            </div>
            {reviewed === 0 && (
              <p className="text-xs text-amber-300">
                Accept, reject, or edit at least one rewrite above to enable
                export.
              </p>
            )}
          </section>
        </>
      )}
    </div>
  );
}
