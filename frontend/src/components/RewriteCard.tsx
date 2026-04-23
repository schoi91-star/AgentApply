import { useState } from "react";
import { api, ApiError } from "../lib/api";
import type {
  RewriteImpact,
  RewriteRecord,
  RewriteStatus,
} from "../lib/types";

type Props = {
  rewrite: RewriteRecord;
  onChange: (next: RewriteRecord) => void;
};

function StatusPill({ status }: { status: RewriteStatus }) {
  const cls =
    status === "accepted"
      ? "bg-emerald-900/50 text-emerald-300"
      : status === "edited"
        ? "bg-indigo-900/50 text-indigo-300"
        : status === "rejected"
          ? "bg-rose-900/50 text-rose-300"
          : "bg-slate-700 text-slate-300";
  return (
    <span className={`text-xs px-2 py-0.5 rounded ${cls}`}>{status}</span>
  );
}

function ImpactBadge({ impact }: { impact: RewriteImpact | null }) {
  if (!impact) return null;
  const cls =
    impact === "high"
      ? "bg-amber-900/50 text-amber-300"
      : impact === "medium"
        ? "bg-sky-900/50 text-sky-300"
        : "bg-slate-700 text-slate-300";
  return (
    <span className={`text-xs px-2 py-0.5 rounded ${cls}`}>
      impact: {impact}
    </span>
  );
}

export default function RewriteCard({ rewrite, onChange }: Props) {
  const [open, setOpen] = useState(rewrite.status === "pending");
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(
    rewrite.final_text || rewrite.suggested_text
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function setStatus(status: RewriteStatus, finalText?: string) {
    setBusy(true);
    setError(null);
    try {
      const body: { status: RewriteStatus; final_text?: string } = { status };
      if (finalText !== undefined) body.final_text = finalText;
      const updated = await api.patch<RewriteRecord>(
        `/api/rewrite/${rewrite.id}`,
        body
      );
      onChange(updated);
      setEditing(false);
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : (e as Error).message || "Update failed"
      );
    } finally {
      setBusy(false);
    }
  }

  const shownText =
    rewrite.status === "edited" && rewrite.final_text
      ? rewrite.final_text
      : rewrite.suggested_text;

  return (
    <article className="rounded-lg border bg-slate-800 overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="w-full text-left px-4 py-3 flex items-start justify-between gap-4 hover:bg-slate-700"
      >
        <div className="min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <code className="text-[10px] bg-slate-700 px-1.5 py-0.5 rounded text-slate-300">
              {rewrite.bullet_id}
            </code>
            <StatusPill status={rewrite.status} />
            <ImpactBadge impact={rewrite.impact} />
          </div>
          <p className="mt-1 text-sm text-slate-200 line-clamp-2">
            {rewrite.original_text}
          </p>
        </div>
        <span className="text-xs text-slate-400 shrink-0 mt-1">
          {open ? "collapse" : "expand"}
        </span>
      </button>

      {open && (
        <div className="border-t px-4 py-3 space-y-3">
          {rewrite.rationale && (
            <div>
              <h4 className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                Rationale
              </h4>
              <p className="text-sm text-slate-200 mt-1">{rewrite.rationale}</p>
            </div>
          )}

          <div className="space-y-2">
            <div className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2">
              <div className="text-[10px] font-semibold uppercase tracking-wide text-slate-400 mb-1">
                Original
              </div>
              <p className="text-sm text-slate-200 whitespace-pre-wrap">
                {rewrite.original_text}
              </p>
            </div>
            <div
              className={`rounded-md border px-3 py-2 ${
                rewrite.status === "edited"
                  ? "border-indigo-800 bg-indigo-950/40"
                  : "border-emerald-800 bg-emerald-950/40"
              }`}
            >
              <div
                className={`text-[10px] font-semibold uppercase tracking-wide mb-1 ${
                  rewrite.status === "edited"
                    ? "text-indigo-300"
                    : "text-emerald-300"
                }`}
              >
                {rewrite.status === "edited" ? "Your edit" : "Suggested"}
              </div>
              <p className="text-sm text-slate-100 whitespace-pre-wrap">
                {shownText}
              </p>
            </div>
          </div>

          {editing ? (
            <div className="space-y-2">
              <textarea
                className="w-full h-24 p-2 rounded border bg-slate-900 text-sm"
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                spellCheck
              />
              <div className="flex items-center gap-2">
                <button
                  className="px-3 py-1.5 rounded-md bg-brand-500 text-white text-sm disabled:opacity-50"
                  onClick={() => setStatus("edited", draft)}
                  disabled={busy || !draft.trim() || draft === rewrite.original_text}
                >
                  Save edit
                </button>
                <button
                  className="px-3 py-1.5 rounded-md border text-sm"
                  onClick={() => {
                    setEditing(false);
                    setDraft(rewrite.final_text || rewrite.suggested_text);
                  }}
                  disabled={busy}
                >
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <div className="flex items-center gap-2 flex-wrap">
              <button
                className="px-3 py-1.5 rounded-md bg-emerald-500 text-white text-sm disabled:opacity-50"
                onClick={() => setStatus("accepted")}
                disabled={busy || rewrite.status === "accepted"}
              >
                Accept
              </button>
              <button
                className="px-3 py-1.5 rounded-md bg-rose-500 text-white text-sm disabled:opacity-50"
                onClick={() => setStatus("rejected")}
                disabled={busy || rewrite.status === "rejected"}
              >
                Reject
              </button>
              <button
                className="px-3 py-1.5 rounded-md border text-sm disabled:opacity-50"
                onClick={() => {
                  setDraft(rewrite.final_text || rewrite.suggested_text);
                  setEditing(true);
                }}
                disabled={busy}
              >
                Edit
              </button>
              {rewrite.status !== "pending" && (
                <button
                  className="ml-auto text-xs text-slate-400 underline disabled:opacity-50"
                  onClick={() => setStatus("pending")}
                  disabled={busy}
                >
                  reset to pending
                </button>
              )}
            </div>
          )}

          {error && (
            <div className="rounded-md bg-rose-950/40 border border-rose-800 text-rose-300 text-sm p-2">
              {error}
            </div>
          )}
        </div>
      )}
    </article>
  );
}
