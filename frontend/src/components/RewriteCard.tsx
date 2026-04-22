import { useState } from "react";
import ReactDiffViewer from "react-diff-viewer-continued";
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
      ? "bg-emerald-100 text-emerald-700"
      : status === "edited"
        ? "bg-indigo-100 text-indigo-700"
        : status === "rejected"
          ? "bg-rose-100 text-rose-700"
          : "bg-slate-100 text-slate-600";
  return (
    <span className={`text-xs px-2 py-0.5 rounded ${cls}`}>{status}</span>
  );
}

function ImpactBadge({ impact }: { impact: RewriteImpact | null }) {
  if (!impact) return null;
  const cls =
    impact === "high"
      ? "bg-amber-100 text-amber-700"
      : impact === "medium"
        ? "bg-sky-100 text-sky-700"
        : "bg-slate-100 text-slate-600";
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
    <article className="rounded-lg border bg-white overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="w-full text-left px-4 py-3 flex items-start justify-between gap-4 hover:bg-slate-50"
      >
        <div className="min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <code className="text-[10px] bg-slate-100 px-1.5 py-0.5 rounded text-slate-600">
              {rewrite.bullet_id}
            </code>
            <StatusPill status={rewrite.status} />
            <ImpactBadge impact={rewrite.impact} />
          </div>
          <p className="mt-1 text-sm text-slate-700 line-clamp-2">
            {rewrite.original_text}
          </p>
        </div>
        <span className="text-xs text-slate-500 shrink-0 mt-1">
          {open ? "collapse" : "expand"}
        </span>
      </button>

      {open && (
        <div className="border-t px-4 py-3 space-y-3">
          {rewrite.rationale && (
            <div>
              <h4 className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Rationale
              </h4>
              <p className="text-sm text-slate-700 mt-1">{rewrite.rationale}</p>
            </div>
          )}

          <div>
            <h4 className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 mb-1">
              Original vs suggested
            </h4>
            <div className="rounded border overflow-hidden text-xs">
              <ReactDiffViewer
                oldValue={rewrite.original_text}
                newValue={shownText}
                splitView={false}
                hideLineNumbers
                showDiffOnly={false}
                useDarkTheme={false}
                styles={{
                  contentText: { fontSize: "12px", fontFamily: "inherit" },
                }}
              />
            </div>
          </div>

          {editing ? (
            <div className="space-y-2">
              <textarea
                className="w-full h-24 p-2 rounded border bg-slate-50 text-sm"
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
                  className="ml-auto text-xs text-slate-500 underline disabled:opacity-50"
                  onClick={() => setStatus("pending")}
                  disabled={busy}
                >
                  reset to pending
                </button>
              )}
            </div>
          )}

          {error && (
            <div className="rounded-md bg-rose-50 border border-rose-200 text-rose-700 text-sm p-2">
              {error}
            </div>
          )}
        </div>
      )}
    </article>
  );
}
