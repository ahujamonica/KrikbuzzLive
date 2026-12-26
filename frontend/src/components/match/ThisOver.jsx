import { MATCH } from "@/constants/testIds";
import { chipClass, chipLabel } from "./ballText";

export const ThisOver = ({ balls, latest }) => {
  const over = balls.filter((b) => b.game === latest.game && b.innings === latest.innings && b.over === latest.over);
  const runs = over.reduce((n, b) => n + b.runs, 0);
  return (
    <section aria-label={`Over ${latest.over}, ${runs} runs`} className="px-1">
      <div className="flex items-center justify-between mb-2">
        <h2 className="font-display text-base font-bold uppercase tracking-wide">Over {latest.over}</h2>
        <span className="font-mono text-[11px] text-slate-400">{runs} runs</span>
      </div>
      <ol data-testid={MATCH.thisOver} className="flex flex-wrap gap-2">
        {over.map((b) => (
          <li key={b.seq} className={`kb-chip h-9 min-w-9 px-2 grid place-items-center rounded-full border text-xs font-bold ${chipClass(b)}`}>
            {chipLabel(b)}
          </li>
        ))}
      </ol>
    </section>
  );
};
