import { MATCH } from "@/constants/testIds";

const Stat = ({ label, value, testId }) => (
  <div>
    <p className="font-mono text-[10px] uppercase tracking-wider text-slate-400">{label}</p>
    <p data-testid={testId} className="font-display text-xl font-bold leading-tight">{value}</p>
  </div>
);

export const Scoreboard = ({ match, ball }) => {
  const team = match.teams.find((t) => t.code === ball.batting_team)?.name ?? ball.batting_team;
  const s = ball.score;
  const need = s.target ? Math.max(s.target - s.runs, 0) : null;
  return (
    <section aria-label="Scoreboard" className="rounded-2xl p-5 kb-scoreboard">
      <div className="flex items-center justify-between">
        <p data-testid={MATCH.battingTeam} className="font-display text-lg font-bold uppercase tracking-wide text-slate-200">{team}</p>
        <p data-testid={MATCH.innings} className="font-mono text-[10px] uppercase tracking-wider text-slate-400">Game {ball.game} · Inns {ball.innings}</p>
      </div>
      <p aria-live="polite" data-testid={MATCH.runsWickets} className="font-display text-6xl font-extrabold leading-none mt-1 tabular-nums">
        {s.runs}<span className="text-slate-500">/</span>{s.wickets}
      </p>
      <div className="grid grid-cols-3 gap-3 mt-4">
        <Stat label="Overs" value={s.overs} testId={MATCH.overs} />
        <Stat label="Run rate" value={s.run_rate.toFixed(2)} testId={MATCH.runRate} />
        <Stat label={s.target ? "Target" : "Format"} value={s.target ?? "T20"} testId={MATCH.target} />
      </div>
      {need !== null && <p className="mt-3 text-sm text-[#FF8F1C] font-medium">Need {need} from {120 - s.legal_balls} balls</p>}
      <div className="mt-4 pt-3 border-t border-[#1F2B3E] flex justify-between gap-3 text-sm">
        <p data-testid={MATCH.batters} className="truncate"><span className="text-white font-medium">{ball.batter}*</span> <span className="text-slate-400">& {ball.non_striker}</span></p>
        <p data-testid={MATCH.bowler} className="text-slate-400 truncate">Bowl: <span className="text-slate-200">{ball.bowler}</span></p>
      </div>
    </section>
  );
};
