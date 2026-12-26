import { RotateCcw, Unplug } from "lucide-react";

const Stat = ({ label, value, testId }) => (
  <div className="rounded-xl bg-[#0B0E14] border border-[#1F2B3E] px-3 py-2 text-center">
    <p data-testid={testId} className="font-display text-2xl font-extrabold tabular-nums">{value}</p>
    <p className="font-mono text-[10px] uppercase tracking-wider text-slate-400">{label}</p>
  </div>
);

const Missed = ({ s }) => (
  <div data-testid="reconnect-missed" className="mt-3">
    <p className="font-display text-base font-bold uppercase">What you missed</p>
    {s.balls === 0 ? (
      <p className="text-sm text-slate-400 mt-1">No balls were bowled while you were away.</p>
    ) : (
      <>
        <div className="grid grid-cols-3 gap-2 mt-2">
          <Stat label="Balls" value={s.balls} testId="reconnect-missed-balls" />
          <Stat label="Runs" value={s.runs} testId="reconnect-missed-runs" />
          <Stat label="Wickets" value={s.wickets} testId="reconnect-missed-wickets" />
        </div>
        <p data-testid="reconnect-missed-range" className="mt-2 font-mono text-[10px] text-slate-500">
          Recovered #{s.fromSeq}–#{s.toSeq} · {s.gapless ? "in order, no gaps" : "gap detected"}
        </p>
      </>
    )}
  </div>
);

const LABEL = { offline: (t) => `Offline… reconnecting in ${t.secondsLeft}s`, recovering: () => "Reconnecting and catching up…" };

export const ReconnectTester = ({ state, onTest, disabled }) => {
  const busy = state && state.phase !== "done";
  return (
    <section aria-label="Reconnect test" className="rounded-2xl border border-[#1F2B3E] bg-[#0B0E14]/60 p-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-xs text-slate-400">Drop the live connection for 10 s, then resume from the last ball.</p>
        <button data-testid="test-reconnect-button" onClick={onTest} disabled={busy || disabled}
          className="shrink-0 flex items-center gap-1.5 rounded-xl border border-[#1F2B3E] bg-[#1A2232] px-3 py-2 text-xs font-bold uppercase tracking-wider hover:border-[#FF8F1C] hover:text-[#FF8F1C] disabled:opacity-50 transition-colors duration-150">
          {busy ? <Unplug className="h-4 w-4" aria-hidden="true" /> : <RotateCcw className="h-4 w-4" aria-hidden="true" />} Test reconnect
        </button>
      </div>
      <div aria-live="polite">
        {busy && <p data-testid="reconnect-status" className="mt-3 text-sm text-amber-300">{LABEL[state.phase](state)}</p>}
        {state?.phase === "done" && <Missed s={state.summary} />}
      </div>
    </section>
  );
};
