import { useState } from "react";
import { Pause, Play, SkipForward } from "lucide-react";
import { toast } from "sonner";
import { api, errorText } from "@/lib/api";
import { MATCH } from "@/constants/testIds";

const Btn = ({ testId, onClick, disabled, icon: Icon, children }) => (
  <button data-testid={testId} onClick={onClick} disabled={disabled}
    className="flex-1 flex items-center justify-center gap-1.5 rounded-xl border border-[#1F2B3E] bg-[#1A2232] py-2.5 text-xs font-bold uppercase tracking-wider hover:border-[#FF8F1C] hover:text-[#FF8F1C] disabled:opacity-50 transition-colors duration-150 active:scale-[0.98]">
    <Icon className="h-4 w-4" aria-hidden="true" /> {children}
  </button>
);

export const AdminSimControls = ({ match, onMatch }) => {
  const [busy, setBusy] = useState(false);
  const send = async (action) => {
    setBusy(true);
    try {
      const { data } = await api.post(`/matches/${match.id}/simulate`, { action });
      if (data.match) onMatch(data.match);
      toast.success(action === "ball" ? `Ball #${data.ball.seq} bowled` : `Simulator ${action}d`);
    } catch (e) {
      toast.error(errorText(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <section data-testid={MATCH.adminControls} aria-label="Admin simulator controls" className="rounded-2xl border border-dashed border-[#FF8F1C]/40 p-4">
      <p className="font-mono text-[10px] uppercase tracking-wider text-[#FF8F1C] mb-3">Admin · Simulator</p>
      <div className="flex gap-2">
        <Btn testId={MATCH.adminNextBall} onClick={() => send("ball")} disabled={busy} icon={SkipForward}>Next ball</Btn>
        {match.paused
          ? <Btn testId={MATCH.adminResume} onClick={() => send("resume")} disabled={busy} icon={Play}>Resume</Btn>
          : <Btn testId={MATCH.adminPause} onClick={() => send("pause")} disabled={busy} icon={Pause}>Pause</Btn>}
      </div>
    </section>
  );
};
