import { useRef, useState } from "react";
import { api, ApiError } from "../lib/api";
import type { ResumeRecord } from "../lib/types";

type Props = {
  onUploaded: (record: ResumeRecord) => void;
};

const ACCEPT = ".pdf,.docx";
const MAX_MB = 5;

export default function ResumeUpload({ onUploaded }: Props) {
  const [dragOver, setDragOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  async function handleFile(file: File) {
    setError(null);
    if (file.size > MAX_MB * 1024 * 1024) {
      setError(`File too large (max ${MAX_MB} MB)`);
      return;
    }
    const name = file.name.toLowerCase();
    if (!name.endsWith(".pdf") && !name.endsWith(".docx")) {
      setError("Only .pdf or .docx are accepted.");
      return;
    }
    const form = new FormData();
    form.append("file", file);
    setBusy(true);
    try {
      const record = await api.upload<ResumeRecord>("/api/resume/upload", form);
      onUploaded(record);
    } catch (e) {
      const msg =
        e instanceof ApiError ? e.message : (e as Error).message || "Upload failed";
      setError(msg);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <div
        className={`rounded-lg border-2 border-dashed p-8 text-center transition-colors ${
          dragOver ? "border-brand-500 bg-brand-500/10" : "border-slate-600 bg-slate-800"
        } ${busy ? "opacity-60 pointer-events-none" : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          const f = e.dataTransfer.files?.[0];
          if (f) void handleFile(f);
        }}
      >
        <p className="text-slate-200 font-medium">
          Drop your resume here, or click to browse.
        </p>
        <p className="mt-1 text-xs text-slate-400">
          PDF or DOCX, up to {MAX_MB} MB.
        </p>
        <button
          type="button"
          className="mt-4 px-4 py-2 rounded-md bg-brand-500 text-white text-sm font-medium hover:bg-brand-600 disabled:opacity-60"
          onClick={() => inputRef.current?.click()}
          disabled={busy}
        >
          {busy ? "Parsing…" : "Choose file"}
        </button>
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPT}
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) void handleFile(f);
            e.target.value = "";
          }}
        />
      </div>
      {error && (
        <div className="mt-3 rounded-md bg-rose-950/40 border border-rose-800 text-rose-300 text-sm p-3">
          {error}
        </div>
      )}
      {busy && (
        <div className="mt-3 text-sm text-slate-300">
          Extracting text and asking Claude for structured JSON. This usually takes
          5–20 seconds.
        </div>
      )}
    </div>
  );
}
