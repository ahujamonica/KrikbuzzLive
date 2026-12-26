import { useEffect, useState } from "react";
import { Trophy } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PLAY } from "@/constants/testIds";

export const Leaderboard = ({ matchId, tick }) => {
  const { user } = useAuth();
  const [rows, setRows] = useState(null);
  useEffect(() => {
    const load = () => api.get(`/matches/${matchId}/leaderboard`).then((r) => setRows(r.data.leaderboard)).catch(() => {});
    load();
    const id = setInterval(load, 30000);
    return () => clearInterval(id);
  }, [matchId, tick]);
  return (
    <section aria-label="Leaderboard" className="rounded-2xl border border-[#1F2B3E] bg-[#0B0E14]/60 p-4">
      <h3 className="font-display text-base font-bold uppercase tracking-wide flex items-center gap-2"><Trophy className="h-4 w-4 text-[#FF8F1C]" aria-hidden="true" /> Leaderboard</h3>
      {rows === null ? <p className="py-4 text-sm text-slate-400">Loading…</p> : rows.length === 0 ? (
        <p data-testid={PLAY.leaderboardEmpty} className="py-4 text-sm text-slate-400">No scored predictions yet. Make a pick to get on the board.</p>
      ) : (
        <ol data-testid={PLAY.leaderboard} className="mt-2">
          {rows.map((r) => (
            <li key={r.user_id} data-testid={PLAY.leaderboardRow}
              className={`flex items-center gap-3 py-2 px-2 rounded-lg ${r.user_id === user.id ? "bg-[#FF8F1C]/10 border border-[#FF8F1C]/30" : ""}`}>
              <span className="w-6 font-mono text-xs text-slate-400">{r.rank}</span>
              <span className="flex-1 truncate text-sm">{r.name}{r.user_id === user.id ? " (you)" : ""}</span>
              <span className="font-mono text-[10px] text-slate-500">{r.exact}×10 · {r.adjacent}×3</span>
              <span className="font-display text-lg font-bold w-10 text-right">{r.points}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
};
