import { useEffect, useState } from "react";
import ResumeUpload from "../components/ResumeUpload";
import ResumeEditor from "../components/ResumeEditor";
import { api, ApiError } from "../lib/api";
import { LAST_RESUME_KEY, type ResumeRecord } from "../lib/types";

export default function Upload() {
  const [record, setRecord] = useState<ResumeRecord | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // If the user previously uploaded a resume in this browser, offer to load it.
  useEffect(() => {
    const last = localStorage.getItem(LAST_RESUME_KEY);
    if (!last) return;
    setLoading(true);
    api
      .get<ResumeRecord>(`/api/resume/${last}`)
      .then((r) => setRecord(r))
      .catch((e) => {
        // If it's gone, clear the reference silently.
        if (e instanceof ApiError && e.status === 404) {
          localStorage.removeItem(LAST_RESUME_KEY);
        } else if (e instanceof Error) {
          setError(e.message);
        }
      })
      .finally(() => setLoading(false));
  }, []);

  function handleUploaded(r: ResumeRecord) {
    setRecord(r);
    localStorage.setItem(LAST_RESUME_KEY, r.id);
  }

  function handleSaved(r: ResumeRecord) {
    setRecord(r);
  }

  function handleClear() {
    localStorage.removeItem(LAST_RESUME_KEY);
    setRecord(null);
  }

  return (
    <div className="space-y-6">
      <section>
        <h1 className="text-2xl font-semibold">Upload resume</h1>
        <p className="mt-1 text-slate-300 text-sm">
          Upload a PDF or DOCX resume. The parser extracts text and asks Claude
          to produce structured JSON. You can edit the JSON before saving.
        </p>
      </section>

      {loading && !record && (
        <div className="text-sm text-slate-400">Loading previous resume…</div>
      )}

      {error && (
        <div className="rounded-md bg-rose-950/40 border border-rose-800 text-rose-300 text-sm p-3">
          {error}
        </div>
      )}

      <ResumeUpload onUploaded={handleUploaded} />

      {record && (
        <>
          <div className="flex items-center justify-between">
            <p className="text-sm text-slate-300">
              Review the parsed JSON below. Fix anything the parser got wrong,
              then Save.
            </p>
            <button
              className="text-xs text-slate-400 underline"
              onClick={handleClear}
            >
              forget this resume
            </button>
          </div>
          <ResumeEditor record={record} onSaved={handleSaved} />
        </>
      )}
    </div>
  );
}
