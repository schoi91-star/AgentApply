import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import JDInput from "../components/JDInput";
import JDAnalysis from "../components/JDAnalysis";
import MatchScoreCard from "../components/MatchScoreCard";
import { api, ApiError } from "../lib/api";
import {
  LAST_JD_KEY,
  LAST_MATCH_KEY,
  LAST_RESUME_KEY,
  type JDRecord,
  type MatchRecord,
  type ResumeRecord,
} from "../lib/types";

export default function JobMatch() {
  const navigate = useNavigate();
  const [resume, setResume] = useState<ResumeRecord | null>(null);
  const [jd, setJD] = useState<JDRecord | null>(null);
  const [match, setMatch] = useState<MatchRecord | null>(null);
  const [scoring, setScoring] = useState(false);
  const [scoreError, setScoreError] = useState<string | null>(null);

  // Load last resume
  useEffect(() => {
    const id = localStorage.getItem(LAST_RESUME_KEY);
    if (!id) return;
    api
      .get<ResumeRecord>(`/api/resume/${id}`)
      .then(setResume)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404)
          localStorage.removeItem(LAST_RESUME_KEY);
      });
  }, []);

  // Load last JD
  useEffect(() => {
    const id = localStorage.getItem(LAST_JD_KEY);
    if (!id) return;
    api
      .get<JDRecord>(`/api/jd/${id}`)
      .then(setJD)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404)
          localStorage.removeItem(LAST_JD_KEY);
      });
  }, []);

  // Load last match and only keep it if it still matches the current resume+JD pair
  useEffect(() => {
    const id = localStorage.getItem(LAST_MATCH_KEY);
    if (!id) return;
    api
      .get<MatchRecord>(`/api/match/${id}`)
      .then((m) => setMatch(m))
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404)
          localStorage.removeItem(LAST_MATCH_KEY);
      });
  }, []);

  // Clear stale match when resume or JD changes underneath it.
  useEffect(() => {
    if (!match) return;
    const stale =
      (resume && match.resume_id !== resume.id) ||
      (jd && match.jd_id !== jd.id);
    if (stale) {
      setMatch(null);
      localStorage.removeItem(LAST_MATCH_KEY);
    }
  }, [match, resume, jd]);

  async function runScore() {
    if (!resume || !jd) return;
    setScoring(true);
    setScoreError(null);
    try {
      const m = await api.post<MatchRecord>("/api/match", {
        resume_id: resume.id,
        jd_id: jd.id,
      });
      setMatch(m);
      localStorage.setItem(LAST_MATCH_KEY, m.id);
    } catch (e) {
      setScoreError(
        e instanceof ApiError ? e.message : (e as Error).message || "Scoring failed"
      );
    } finally {
      setScoring(false);
    }
  }

  function handleAnalyzed(rec: JDRecord) {
    setJD(rec);
    localStorage.setItem(LAST_JD_KEY, rec.id);
    // New JD invalidates any existing match.
    setMatch(null);
    localStorage.removeItem(LAST_MATCH_KEY);
  }

  function replaceJD() {
    localStorage.removeItem(LAST_JD_KEY);
    localStorage.removeItem(LAST_MATCH_KEY);
    setJD(null);
    setMatch(null);
  }

  return (
    <div className="space-y-6">
      <section>
        <h1 className="text-2xl font-semibold">Match</h1>
        <p className="mt-1 text-slate-300 text-sm">
          Paste a job description, score how well your resume fits, and proceed
          to rewrite suggestions.
        </p>
      </section>

      <section className="rounded-lg border bg-slate-800 p-4">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="font-semibold text-sm">Resume</h2>
            {!resume && (
              <p className="text-sm text-slate-300 mt-1">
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
                  <span className="text-slate-400">
                    {" "}
                    · {resume.source_file}
                  </span>
                )}
              </div>
            )}
          </div>
          {resume && (
            <Link to="/upload" className="text-xs text-slate-400 underline">
              change
            </Link>
          )}
        </div>
      </section>

      {!jd && <JDInput onAnalyzed={handleAnalyzed} />}
      {jd && (
        <>
          <div className="flex justify-end">
            <button
              className="text-xs text-slate-400 underline"
              onClick={replaceJD}
            >
              paste a different JD
            </button>
          </div>
          <JDAnalysis record={jd} />
        </>
      )}

      {resume && jd && !match && (
        <section className="rounded-lg border bg-slate-800 p-4 flex items-center justify-between">
          <div>
            <h2 className="font-semibold text-sm">Score this match</h2>
            <p className="text-xs text-slate-400 mt-1">
              Claude will score your resume against this JD on five dimensions.
            </p>
          </div>
          <button
            className="px-4 py-2 rounded-md bg-brand-500 text-white text-sm font-medium disabled:opacity-50"
            onClick={runScore}
            disabled={scoring}
          >
            {scoring ? "Scoring…" : "Score match"}
          </button>
        </section>
      )}

      {scoreError && (
        <div className="rounded-md bg-rose-950/40 border border-rose-800 text-rose-300 text-sm p-3">
          {scoreError}
        </div>
      )}

      {match && (
        <>
          <MatchScoreCard record={match} />
          <section className="rounded-lg border bg-slate-800 p-4 flex items-center justify-between">
            <div>
              <h2 className="font-semibold text-sm">Generate rewrites</h2>
              <p className="text-xs text-slate-400 mt-1">
                Ask Claude for bullet-level rewrite suggestions targeting the
                weak dimensions.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                className="text-xs text-slate-400 underline"
                onClick={runScore}
                disabled={scoring}
              >
                re-score
              </button>
              <button
                className="px-4 py-2 rounded-md bg-brand-500 text-white text-sm font-medium"
                onClick={() => navigate("/review")}
              >
                Go to rewrites
              </button>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
