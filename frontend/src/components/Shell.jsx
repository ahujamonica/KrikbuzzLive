import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { HOME } from "@/constants/testIds";

const HealthBadge = () => {
  const [ok, setOk] = useState(null);
  useEffect(() => {
    api.get("/health").then((r) => setOk(r.data.status === "ok")).catch(() => setOk(false));
  }, []);
  const label = ok === null ? "Checking" : ok ? "API online" : "API offline";
  const color = ok === null ? "bg-slate-500" : ok ? "bg-emerald-400" : "bg-red-500";
  return (
    <span data-testid={HOME.healthBadge} role="status" className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-wider text-slate-400">
      <span className={`h-1.5 w-1.5 rounded-full ${color} ${ok ? "kb-pulse" : ""}`} aria-hidden="true" />
      {label}
    </span>
  );
};

export const Shell = ({ children, right }) => (
  <div className="kb-app min-h-screen flex flex-col items-center px-3 py-4 sm:p-6">
    <main className="kb-frame w-full max-w-md lg:max-w-6xl mx-auto flex flex-col min-h-[92vh] rounded-3xl overflow-hidden relative">
      <header className="px-5 py-4 border-b border-[#1F2B3E] flex items-center justify-between sticky top-0 z-40 bg-[#111722]/95 backdrop-blur-md">
        <span data-testid={HOME.brandLogo} className="font-display text-2xl font-extrabold uppercase tracking-tight">
          Krik<span className="text-[#FF8F1C]">buzz</span> <span className="text-xs align-top text-red-400">Live</span>
        </span>
        {right}
      </header>
      <div className="flex-1 flex flex-col">{children}</div>
      <footer className="px-5 py-3 border-t border-[#1F2B3E] bg-[#0B0E14]/80 flex items-center justify-between">
        <HealthBadge />
        <span className="font-mono text-[10px] uppercase tracking-wider text-slate-500">Krikbuzz · Live demo</span>
      </footer>
    </main>
  </div>
);
