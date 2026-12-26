import { Sparkles } from "lucide-react";

export const InningsSummary = ({ summary }) => summary && (
  <section data-testid="innings-summary" aria-label={`Innings ${summary.innings} summary`} className="rounded-2xl border border-[#FF8F1C]/40 bg-[#FF8F1C]/5 p-4 mb-4 kb-rise">
    <p className="font-mono text-[10px] uppercase tracking-wider text-[#FF8F1C] flex items-center gap-1.5">
      <Sparkles className="h-3.5 w-3.5" aria-hidden="true" /> Game {summary.game} · Innings {summary.innings} summary
      {summary.source === "ai" && <span className="ml-1 border border-[#FF8F1C]/40 rounded px-1">AI</span>}
    </p>
    <p data-testid="innings-summary-headline" className="mt-1 font-display text-lg font-bold leading-snug">{summary.headline}</p>
    <ol data-testid="innings-summary-highlights" className="mt-2 flex flex-col gap-1.5 text-sm text-slate-300">
      {summary.highlights.map((h, i) => (
        <li key={i} className="flex gap-2"><span className="font-mono text-xs text-[#FF8F1C] mt-0.5">{i + 1}</span>{h}</li>
      ))}
    </ol>
  </section>
);
