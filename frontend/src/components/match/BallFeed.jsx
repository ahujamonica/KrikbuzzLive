import { MATCH } from "@/constants/testIds";
import { ballNotation, chipClass, chipLabel, outcomeText } from "./ballText";

const accent = (b) => (b.wicket ? "kb-feed-wicket" : b.extra_type ? "" : b.runs_bat === 6 ? "kb-feed-six" : b.runs_bat === 4 ? "kb-feed-four" : "");

const Commentary = ({ b }) => (b.commentary ? (
  <p data-testid="ball-commentary" className="text-xs text-slate-300/80 mt-1">
    {b.commentary_source === "ai" && <span className="font-mono text-[9px] text-[#FF8F1C] border border-[#FF8F1C]/40 rounded px-1 mr-1.5" aria-label="AI commentary">AI</span>}
    {b.commentary}
  </p>
) : (
  <span data-testid="ball-commentary-loading" className="kb-skeleton block h-3 w-2/3 mt-2 rounded" role="status" aria-label="Commentary loading" />
));

const FeedItem = ({ b }) => (
  <li data-testid={MATCH.feedItem} data-seq={b.seq} className={`kb-feed-in flex gap-3 py-3 pl-2 border-b border-[#1F2B3E] last:border-0 ${accent(b)}`}>
    <span aria-hidden="true" className={`shrink-0 h-8 w-8 grid place-items-center rounded-full border text-[11px] font-bold ${chipClass(b)}`}>{chipLabel(b)}</span>
    <div className="min-w-0">
      <p className="text-sm">
        <span className="font-mono text-xs text-slate-400 mr-2">{ballNotation(b)}</span>
        {b.bowler} to {b.batter}, <span className={b.wicket ? "text-red-400 font-bold" : b.runs_bat >= 4 && !b.extra_type ? "text-[#FFB25C] font-bold" : "font-medium"}>{outcomeText(b)}</span>
      </p>
      <Commentary b={b} />
      {b.innings_complete && (
        <p className="text-xs text-[#FF8F1C] mt-1 font-semibold">
          {b.result ?? `End of innings: ${b.score.runs}/${b.score.wickets} (${b.score.overs})`}
        </p>
      )}
    </div>
  </li>
);

export const BallFeed = ({ balls }) => (
  <section aria-label="Ball by ball" className="rounded-2xl bg-[#0B0E14]/60 border border-[#1F2B3E] px-4">
    <h2 className="font-display text-base font-bold uppercase tracking-wide pt-4">Ball by ball</h2>
    {balls.length === 0 ? (
      <p data-testid={MATCH.feedEmpty} className="py-6 text-sm text-slate-400">Waiting for the first ball…</p>
    ) : (
      <ol data-testid={MATCH.feed} tabIndex={0} aria-label="Ball by ball, newest first" className="max-h-[28rem] overflow-y-auto focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#FF8F1C] rounded">
        {[...balls].reverse().map((b) => <FeedItem key={b.seq} b={b} />)}
      </ol>
    )}
  </section>
);
