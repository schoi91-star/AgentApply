import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import JDInput from "../components/JDInput";
import JDAnalysis from "../components/JDAnalysis";
import { api, ApiError } from "../lib/api";
import {
  LAST_JD_KEY,
  LAST_RESUME_KEY,
  type JDRecord,
  type ResumeRecord,
} from "../lib/types";

export default function JobMatch() {
  const [resume, setResume] = useState<ResumeRecord | null>(null);
  const [jd, setJD] = useState<JDRecord | null>(null);
  const [loadingResume, setLoadingResume] = useState(false);
  const [loadingJD, setLoadingJD] = useState(false);

  // Load last resume from localStorage (needed to score in Stage 4)
  useEffect(() => {
    const lastResume = localStorage.getItem(LAST_RESUME_KEY);
    if (!lastResume) return;
    setLoadingResume(true);
    api
      .get<ResumeRecord>(`/api/resume/${lastResume}`)
      .then(setResume)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404) {
          localStorage.removeItem(LAST_RESUME_KEY);
        }
      })
      .finally(() => setLoadingResume(false));
  }, []);

  // Load last JD from localStorage
  useEffect(() => {
    const lastJD = localStorage.getItem(LAST_JD_KEY);
    if (!lastJD) return;
    setLoadingJD(true);
    api
      .get<JDRecord>(`/api/jd/${lastJD}`)
      .then(setJD)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404) {
          localStorage.removeItem(LAST_JD_KEY);
        }
      })
      .finally(() => setLoadingJD(false));
  }, []);

  function handleAnalyzed(rec: JDRecord) {
    setJD(rec);
    localStorage.setItem(LAST_JD_KEY, rec.id);
  }

  function replaceJD() {
    localStorage.removeItem(LAST_JD_KEY);
    setJD(null);
  }

  return (
    <div className="space-y-6">
      <section>
        <h1 className="text-2xl font-semibold">Match</h1>
        <p className="mt-1 text-slate-600 text-sm">
          Paste a job description to analyze it. In the next step we'll score
          your resume against it.
        </p>
      </section>

      {/* Resume status card */}
      <section className="rounded-lg border bg-white p-4">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="font-semibold text-sm">Resume</h2>
            {loadingResume && (
              <p className="text-xs text-slate-500 mt-1">Loading…</p>
            )}
            {!loadingResume && !resume && (
              <p className="text-sm text-slate-600 mt-1">
                No resume yet.{" "}
                <Link to="/upload" className="text-brand-600 underline">
                  Upload one first
                </Link>
                .
              </p>
            )}
            {resume && (
              <div className="text-sm mt-1">
                <span className="font-medium">
                  {resume.resume.contact.name || "(unnamed)"}
                </span>
                {resume.source_file && (
                  <span className="text-slate-500"> · {resume.source_file}</span>
                )}
              </div>
            )}
          </div>
          {resume && (
            <Link to="/upload" className="text-xs text-slate-500 underline">
              change
            </Link>
          )}
        </div>
      </section>

      {/* JD input or JD analysis */}
      {loadingJD && !jd && (
        <div className="text-sm text-slate-500">Loading previous JD…</div>
      )}
      {!jd && <JDInput onAnalyzed={handleAnalyzed} />}
      {jd && (
        <>
          <div className="flex justify-end">
            <button
              className="text-xs text-slate-500 underline"
              onClick={replaceJD}
            >
              paste a different JD
            </button>
          </div>
          <JDAnalysis record={jd} />

          {/* Stage 4 will render the Score / Generate rewrites section here */}
          <section className="rounded-lg border border-dashed bg-slate-50 p-4 text-sm text-slate-600">
            Next: score this resume against this JD. (Stage 4)
          </section>
        </>
      )}
    </div>
  );
}
