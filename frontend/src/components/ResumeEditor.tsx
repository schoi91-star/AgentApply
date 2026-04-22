import { useEffect, useMemo, useState } from "react";
import { api, ApiError } from "../lib/api";
import type { Resume, ResumeRecord } from "../lib/types";

type Props = {
  record: ResumeRecord;
  onSaved: (next: ResumeRecord) => void;
};

function confidenceBadge(conf: number | null | undefined) {
  if (conf == null) {
    return (
      <span className="text-xs text-slate-500 bg-slate-100 px-2 py-0.5 rounded">
        confidence: unknown
      </span>
    );
  }
  const pct = Math.round(conf * 100);
  const color =
    pct >= 85
      ? "bg-emerald-100 text-emerald-700"
      : pct >= 70
        ? "bg-amber-100 text-amber-700"
        : "bg-rose-100 text-rose-700";
  return (
    <span className={`text-xs px-2 py-0.5 rounded ${color}`}>
      parse confidence: {pct}%
    </span>
  );
}

export default function ResumeEditor({ record, onSaved }: Props) {
  const initial = useMemo(
    () => JSON.stringify(record.resume, null, 2),
    [record.resume]
  );
  const [draft, setDraft] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    setDraft(JSON.stringify(record.resume, null, 2));
    setError(null);
    setMessage(null);
  }, [record]);

  const dirty = draft !== initial;

  async function save() {
    setError(null);
    setMessage(null);
    let parsed: Resume;
    try {
      parsed = JSON.parse(draft) as Resume;
    } catch (e) {
      setError("Invalid JSON: " + (e as Error).message);
      return;
    }
    setBusy(true);
    try {
      const next = await api.patch<ResumeRecord>(`/api/resume/${record.id}`, {
        resume: parsed,
      });
      onSaved(next);
      setMessage("Saved.");
    } catch (e) {
      const msg =
        e instanceof ApiError ? e.message : (e as Error).message || "Save failed";
      setError(msg);
    } finally {
      setBusy(false);
    }
  }

  function revert() {
    setDraft(initial);
    setError(null);
    setMessage(null);
  }

  return (
    <section className="rounded-lg border bg-white p-4 space-y-3">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="font-semibold">Parsed resume</h2>
          <p className="text-xs text-slate-500 font-mono mt-0.5">id: {record.id}</p>
          {record.source_file && (
            <p className="text-xs text-slate-500 font-mono">
              source: {record.source_file}
            </p>
          )}
        </div>
        <div className="flex items-center gap-2">
          {confidenceBadge(record.resume.metadata.parse_confidence)}
        </div>
      </div>

      <textarea
        className="w-full h-[460px] font-mono text-xs p-3 rounded border bg-slate-50 resize-y"
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        spellCheck={false}
      />

      <div className="flex items-center gap-2">
        <button
          className="px-4 py-2 rounded-md bg-brand-500 text-white text-sm font-medium disabled:opacity-50"
          onClick={save}
          disabled={busy || !dirty}
        >
          {busy ? "Saving…" : "Save"}
        </button>
        <button
          className="px-3 py-2 rounded-md border text-sm disabled:opacity-50"
          onClick={revert}
          disabled={busy || !dirty}
        >
          Revert
        </button>
        {dirty && <span className="text-xs text-amber-600">unsaved changes</span>}
        {message && !dirty && (
          <span className="text-xs text-emerald-600">{message}</span>
        )}
      </div>

      {error && (
        <div className="rounded-md bg-rose-50 border border-rose-200 text-rose-700 text-sm p-3 whitespace-pre-wrap">
          {error}
        </div>
      )}
    </section>
  );
}
