import { useState } from "react";
import { api, ApiError } from "../lib/api";
import type { JDRecord } from "../lib/types";

type Props = {
  onAnalyzed: (record: JDRecord) => void;
  initialText?: string;
};

const MAX_CHARS = 60000;

export default function JDInput({ onAnalyzed, initialText = "" }: Props) {
  const [text, setText] = useState(initialText);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function analyze() {
    setError(null);
    const trimmed = text.trim();
    if (trimmed.length < 30) {
      setError("Paste the full JD text — at least a few sentences.");
      return;
    }
    setBusy(true);
    try {
      const rec = await api.post<JDRecord>("/api/jd", { text: trimmed });
      onAnalyzed(rec);
    } catch (e) {
      setError(
        e instanceof ApiError
          ? e.message
          : (e as Error).message || "Analysis failed"
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-lg border bg-slate-800 p-4 space-y-3">
      <div className="flex items-baseline justify-between">
        <h2 className="font-semibold">Job description</h2>
        <span className="text-xs text-slate-400">
          {text.length.toLocaleString()} / {MAX_CHARS.toLocaleString()}
        </span>
      </div>
      <textarea
        className="w-full h-[260px] p-3 rounded border bg-slate-900 text-sm resize-y"
        placeholder="Paste the full job description here. No URLs — paste the text itself."
        value={text}
        onChange={(e) => setText(e.target.value.slice(0, MAX_CHARS))}
        spellCheck={false}
      />
      <div className="flex items-center gap-2">
        <button
          className="px-4 py-2 rounded-md bg-brand-500 text-white text-sm font-medium disabled:opacity-50"
          onClick={analyze}
          disabled={busy || text.trim().length < 30}
        >
          {busy ? "Analyzing…" : "Analyze"}
        </button>
        {busy && (
          <span className="text-xs text-slate-300">
            Asking Claude to extract requirements. 3–10 seconds.
          </span>
        )}
      </div>
      {error && (
        <div className="rounded-md bg-rose-950/40 border border-rose-800 text-rose-300 text-sm p-3">
          {error}
        </div>
      )}
    </section>
  );
}
