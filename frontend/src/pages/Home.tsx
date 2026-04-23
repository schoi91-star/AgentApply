import { useEffect, useState } from "react";
import { api, HealthResponse } from "../lib/api";

export default function Home() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .get<HealthResponse>("/api/health")
      .then((r) => {
        if (!cancelled) setHealth(r);
      })
      .catch((e) => {
        if (!cancelled) setError(e.message ?? "Failed to reach backend");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="space-y-6">
      <section>
        <h1 className="text-2xl font-semibold">Welcome</h1>
        <p className="mt-2 text-slate-300">
          AgentApply helps you match your resume to a job description and
          suggests targeted rewrites.
        </p>
      </section>

      <section className="rounded-lg border bg-slate-800 p-4">
        <h2 className="font-semibold mb-2">Backend health</h2>
        {error && (
          <div className="text-rose-300 text-sm">
            Error reaching /api/health: {error}
          </div>
        )}
        {!error && !health && (
          <div className="text-slate-400 text-sm">Checking…</div>
        )}
        {health && (
          <ul className="text-sm space-y-1">
            <li>
              <span className="text-slate-400">status:</span>{" "}
              <span className="font-mono">{health.status}</span>
            </li>
            <li>
              <span className="text-slate-400">Anthropic configured:</span>{" "}
              <span
                className={
                  health.anthropic_configured
                    ? "text-emerald-300"
                    : "text-amber-300"
                }
              >
                {String(health.anthropic_configured)}
              </span>
            </li>
            <li>
              <span className="text-slate-400">Database configured:</span>{" "}
              <span
                className={
                  health.db_configured
                    ? "text-emerald-300"
                    : "text-amber-300"
                }
              >
                {String(health.db_configured)}
              </span>
            </li>
          </ul>
        )}
      </section>
    </div>
  );
}
