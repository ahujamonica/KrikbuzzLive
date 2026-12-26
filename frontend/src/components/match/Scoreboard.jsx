import { MATCH } from "@/constants/testIds";
import { ballNotation } from "./ballText";

const Stat = ({ label, value, testId }) => (
  <div className="kb-stat px-3 py-2">
    <p className="font-mono text-[10px] uppercase tracking-wider text-slate-400">{label}</p>
    <p data-testid={testId} className="font-display text-xl font-bold leading-tight tabular-nums">{value}</p>
  </div>
);

const HIGHLIGHT = { W: ["WICKET", "kb-hl-wicket"], 6: ["SIX", "kb-hl-six"], 4: ["FOUR", "kb-hl-four"] };

const LastBallHighlight = ({ ball }) => {
  const key = ball.wicket ? "W" : ball.extra_type ? null : ball.runs_bat;
  const hl = HIGHLIGHT[key];
  if (!hl) return null;
  return (
    <span key={ball.seq} data-testid="scoreboard-highlight" className={`kb-highlight ${hl[1]} font-display font-extrabold uppercase tracking-wider`}>
      {hl[0]}
    </span>
  );
};

export const Scoreboard = ({ match, ball }) => {
  const team = match.teams.find((t) => t.code === ball.batting_team)?.name ?? ball.batting_team;
  const other = match.teams.find((t) => t.code === ball.bowling_team)?.name ?? ball.bowling_team;
  const s = ball.score;
  const need = s.target ? Math.max(s.target - s.runs, 0) : null;
  return (
    <section aria-label="Scoreboard" className="kb-scoreboard rounded-2xl overflow-hidden">
      <div className="kb-score-strip flex items-center justify-between px-4 py-2">
        <p data-testid={MATCH.battingTeam} className="font-display text-base font-bold uppercase tracking-wide">{team} <span className="text-white/60 font-medium normal-case text-sm">bat vs {other}</span></p>
        <p data-testid={MATCH.innings} className="font-mono text-[10px] uppercase tracking-wider text-white/70">Game {ball.game} · Inns {ball.innings}</p>
      </div>
      <div className="px-4 pt-3 pb-4">
        <div className="flex items-end justify-between gap-3">
          <p data-testid={MATCH.runsWickets} aria-label={`${team} ${s.runs} for ${s.wickets}`} className="font-display text-6xl sm:text-7xl font-extrabold leading-none tabular-nums">
            {s.runs}<span className="text-slate-500">/</span>{s.wickets}
          </p>
          <LastBallHighlight ball={ball} />
        </div>
        <div className="grid grid-cols-3 gap-2 mt-4">
          <Stat label="Overs" value={s.overs} testId={MATCH.overs} />
          <Stat label="Run rate" value={s.run_rate.toFixed(2)} testId={MATCH.runRate} />
          <Stat label={s.target ? "Target" : "Format"} value={s.target ?? "T20"} testId={MATCH.target} />
        </div>
        {need !== null && <p className="mt-3 text-sm text-[#FF8F1C] font-semibold">Need {need} from {120 - s.legal_balls} balls</p>}
        <div className="mt-4 pt-3 border-t border-white/10 grid grid-cols-[1fr_auto] gap-3 text-sm">
          <p data-testid={MATCH.batters} className="truncate"><span className="text-white font-semibold">{ball.batter}*</span> <span className="text-slate-400">& {ball.non_striker}</span></p>
          <p data-testid={MATCH.bowler} className="text-slate-400 truncate">Bowl <span className="text-slate-200">{ball.bowler}</span></p>
        </div>
        <p className="mt-1 font-mono text-[10px] text-slate-500">Last ball {ballNotation(ball)}</p>
      </div>
    </section>
  );
};
