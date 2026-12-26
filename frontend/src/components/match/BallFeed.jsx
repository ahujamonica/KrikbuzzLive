import { MATCH } from "@/constants/testIds";
import { ballNotation, chipClass, chipLabel, outcomeText } from "./ballText";

const FeedItem = ({ b }) => (
  <li data-testid={MATCH.feedItem} data-seq={b.seq} className="kb-feed-in flex gap-3 py-3 border-b border-[#1F2B3E] last:border-0">
    <span className={`shrink-0 h-8 w-8 grid place-items-center rounded-full border text-[11px] font-bold ${chipClass(b)}`}>{chipLabel(b)}</span>
    <div className="min-w-0">
      <p className="text-sm">
        <span className="font-mono text-xs text-slate-400 mr-2">{ballNotation(b)}</span>
        {b.bowler} to {b.batter}, <span className={b.wicket ? "text-red-400 font-bold" : "font-medium"}>{outcomeText(b)}</span>
      </p>
      {b.commentary ? (
        <p data-testid="ball-commentary" className="text-xs text-slate-400 mt-1 italic">
          {b.commentary_source === "ai" && <span className="not-italic font-mono text-[9px] text-[#FF8F1C] border border-[#FF8F1C]/40 rounded px-1 mr-1.5">AI</span>}
          {b.commentary}
        </p>
      ) : (
        <p data-testid="ball-commentary-pending" className="text-xs text-slate-600 mt-1">Commentary on the way…</p>
      )}
      {b.innings_complete && (
        <p className="text-xs text-[#FF8F1C] mt-1 font-medium">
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
      <ol data-testid={MATCH.feed} className="max-h-80 overflow-y-auto">
        {[...balls].reverse().map((b) => <FeedItem key={b.seq} b={b} />)}
      </ol>
    )}
  </section>
);
