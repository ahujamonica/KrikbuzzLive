import { useState } from "react";
import { Loader2, Sparkles } from "lucide-react";
import { api, errorText } from "@/lib/api";
import { PLAY } from "@/constants/testIds";

const SUGGESTIONS = ["Who is the top scorer?", "Who has the most wickets?", "What's the score?", "How many runs are needed?"];

export const AskPanel = ({ matchId }) => {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const ask = async (q) => {
    if (!q.trim()) return;
    setBusy(true); setError(null); setQuestion(q);
    try {
      const { data } = await api.post(`/matches/${matchId}/ask`, { question: q });
      setAnswer({ q, ...data });
    } catch (e) { setError(errorText(e)); } finally { setBusy(false); }
  };

  return (
    <section data-testid={PLAY.askPanel} aria-label="Ask the match" className="rounded-2xl border border-[#1F2B3E] bg-[#0B0E14]/60 p-4">
      <form onSubmit={(e) => { e.preventDefault(); ask(question); }} className="flex gap-2">
        <label htmlFor="ask-input" className="sr-only">Your question</label>
        <input id="ask-input" data-testid={PLAY.askInput} value={question} maxLength={300} onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about this match…" className="kb-input flex-1 rounded-xl border px-3 py-2 text-sm" />
        <button data-testid={PLAY.askSubmit} disabled={busy || question.trim().length < 2}
          className="rounded-xl bg-[#FF8F1C] px-3 text-xs font-bold uppercase text-black hover:bg-[#FFA143] disabled:opacity-50 transition-colors duration-150">
          {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-label="Thinking" /> : "Ask"}
        </button>
      </form>
      <div className="flex flex-wrap gap-2 mt-3">
        {SUGGESTIONS.map((s) => (
          <button key={s} data-testid={PLAY.askSuggestion} onClick={() => ask(s)} disabled={busy}
            className="rounded-full border border-[#1F2B3E] bg-[#1A2232] px-3 py-1 text-xs hover:border-[#FF8F1C] transition-colors duration-150">{s}</button>
        ))}
      </div>
      {answer && (
        <div data-testid={PLAY.askAnswer} aria-live="polite" className="mt-4 rounded-xl bg-[#1A2232] border border-[#1F2B3E] p-3">
          <p className="font-mono text-[10px] text-slate-500">{answer.q}</p>
          <p className="mt-1 text-sm flex gap-2"><Sparkles className="h-4 w-4 shrink-0 text-[#FF8F1C]" aria-hidden="true" />{answer.answer}</p>
          <p className="mt-2 font-mono text-[9px] uppercase tracking-wider text-slate-500">{answer.source === "refusal" ? "Not in the match data" : `Answered from stored match data${answer.source === "ai" ? " · worded by AI" : ""}`}</p>
        </div>
      )}
      {error && <p data-testid={PLAY.askError} role="alert" className="mt-3 text-xs text-red-400">{error}</p>}
    </section>
  );
};
