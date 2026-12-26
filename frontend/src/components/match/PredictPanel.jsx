import { useCallback, useEffect, useState } from "react";
import { Loader2, Lock, Target } from "lucide-react";
import { api, errorText } from "@/lib/api";
import { PLAY } from "@/constants/testIds";

const BUCKETS = ["0-5", "6-10", "11+"];

const resultText = (p) => {
  if (p.status === "open") return "Waiting";
  if (p.status === "void") return "Void";
  return `${p.actual_runs} runs · +${p.points}`;
};

const History = ({ items }) => items.length > 0 && (
  <ul data-testid={PLAY.predictHistory} className="mt-4 divide-y divide-[#1F2B3E] text-sm">
    {items.slice(0, 5).map((p) => (
      <li key={p.id} className="flex justify-between py-2">
        <span className="text-slate-400">Inns {p.innings} · Over {p.over} · <span className="text-slate-200">{p.bucket}</span></span>
        <span className={p.points === 10 ? "text-emerald-400 font-bold" : p.points === 3 ? "text-amber-300 font-bold" : "text-slate-500"}>{resultText(p)}</span>
      </li>
    ))}
  </ul>
);

export const PredictPanel = ({ matchId, latest, onScored }) => {
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const overKey = `${latest.game}-${latest.innings}-${latest.over}-${latest.ball_in_over === 6}`;

  const load = useCallback(() => api.get(`/matches/${matchId}/predictions/me`).then((r) => setData(r.data)).catch((e) => setError(errorText(e))), [matchId]);
  useEffect(() => { load(); }, [load, overKey, onScored]);

  const pick = async (bucket) => {
    setBusy(true); setError(null);
    try {
      await api.post(`/matches/${matchId}/predictions`, { innings: data.open.innings, over: data.open.over, bucket });
      await load();
    } catch (e) { setError(errorText(e)); await load(); } finally { setBusy(false); }
  };

  if (!data) return <div className="py-8 grid place-items-center"><Loader2 className="h-5 w-5 animate-spin text-[#FF8F1C]" aria-label="Loading predictions" /></div>;
  const { open, current } = data;
  const inProgress = open.innings === latest.innings && open.game === latest.game && open.over === latest.over + 1 && latest.ball_in_over < 6;
  return (
    <section data-testid={PLAY.predictPanel} aria-label="Predict the next over" className="rounded-2xl border border-[#1F2B3E] bg-[#0B0E14]/60 p-4">
      <p className="font-mono text-[10px] uppercase tracking-wider text-slate-400 flex items-center gap-1.5"><Target className="h-3.5 w-3.5 text-[#FF8F1C]" aria-hidden="true" /> Predicting runs in</p>
      <h3 data-testid={PLAY.predictTarget} className="font-display text-3xl font-extrabold uppercase leading-tight">
        Over {open.over} <span className="text-slate-400 text-lg">· Innings {open.innings}{open.game !== latest.game ? " · next game" : ""}</span>
      </h3>
      <p className="text-xs text-slate-400 mt-1 flex items-center gap-1"><Lock className="h-3 w-3" aria-hidden="true" />
        {inProgress ? `Over ${latest.over} is in progress. ` : ""}Locks when the first ball of over {open.over} is bowled. Exact bucket +10, next bucket +3.
      </p>
      <div role="group" aria-label="Runs bucket" className="grid grid-cols-3 gap-2 mt-4">
        {BUCKETS.map((b) => {
          const chosen = current?.bucket === b;
          return (
            <button key={b} data-testid={PLAY.predictBucket(b)} disabled={busy || !!current} onClick={() => pick(b)} aria-pressed={chosen}
              className={`rounded-xl py-3 font-display text-xl font-bold border transition-colors duration-150 active:scale-[0.98] disabled:cursor-not-allowed ${chosen ? "bg-[#FF8F1C] text-black border-[#FF8F1C]" : "bg-[#1A2232] border-[#1F2B3E] hover:border-[#FF8F1C] disabled:opacity-50"}`}>
              {b}
            </button>
          );
        })}
      </div>
      {current && <p data-testid={PLAY.predictMine} className="mt-3 text-sm text-emerald-300">Your pick for over {current.over}: {current.bucket} runs</p>}
      {error && <p data-testid={PLAY.predictError} role="alert" className="mt-3 text-sm text-red-400">{error}</p>}
      <History items={data.history} />
    </section>
  );
};
