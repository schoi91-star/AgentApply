import { NavLink, Route, Routes } from "react-router-dom";
import Home from "./pages/Home";
import Upload from "./pages/Upload";
import JobMatch from "./pages/JobMatch";
import Review from "./pages/Review";

function NavTab({ to, label }: { to: string; label: string }) {
  return (
    <NavLink
      to={to}
      end={to === "/"}
      className={({ isActive }) =>
        `px-3 py-2 rounded-md text-sm font-medium transition-colors ${
          isActive
            ? "bg-brand-500 text-white"
            : "text-slate-300 hover:bg-slate-700"
        }`
      }
    >
      {label}
    </NavLink>
  );
}

export default function App() {
  return (
    <div className="min-h-screen flex flex-col">
      <header className="border-b bg-slate-800">
        <div className="mx-auto max-w-5xl px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded bg-brand-500" />
            <span className="font-semibold text-lg">AgentApply</span>
          </div>
          <nav className="flex gap-1">
            <NavTab to="/" label="Home" />
            <NavTab to="/upload" label="Upload Resume" />
            <NavTab to="/match" label="Match" />
            <NavTab to="/review" label="Review" />
          </nav>
        </div>
      </header>
      <main className="flex-1 mx-auto max-w-5xl w-full px-4 py-8">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/upload" element={<Upload />} />
          <Route path="/match" element={<JobMatch />} />
          <Route path="/review" element={<Review />} />
        </Routes>
      </main>
      <footer className="border-t bg-slate-800">
        <div className="mx-auto max-w-5xl px-4 py-3 text-xs text-slate-400">
          AgentApply v0.1 — local development
        </div>
      </footer>
    </div>
  );
}
