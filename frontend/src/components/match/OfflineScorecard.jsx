import { useEffect, useState } from "react";
import { WifiOff } from "lucide-react";
import { loadScorecard } from "@/lib/scorecardCache";
import { Scoreboard } from "./Scoreboard";
import { BallFeed } from "./BallFeed";

export const useOnline = () => {
  const [online, setOnline] = useState(navigator.onLine);
  useEffect(() => {
    const on = () => setOnline(true), off = () => setOnline(false);
    window.addEventListener("online", on); window.addEventListener("offline", off);
    return () => { window.removeEventListener("online", on); window.removeEventListener("offline", off); };
  }, []);
  return online;
};

const fmt = (ms) => new Date(ms).toLocaleString([], { hour: "2-digit", minute: "2-digit", day: "numeric", month: "short" });

export const OfflineBanner = ({ savedAt }) => (
  <p data-testid="offline-banner" role="status" className="flex items-center gap-2 rounded-xl border border-amber-400/40 bg-amber-400/10 px-3 py-2 text-sm text-amber-200">
    <WifiOff className="h-4 w-4 shrink-0" aria-hidden="true" />
    <span><strong className="font-bold uppercase tracking-wider">Offline</strong>{savedAt ? <> · updated <span data-testid="offline-updated-at">{fmt(savedAt)}</span></> : null}</span>
  </p>
);

// Read-only last scorecard, used when the match can't be loaded from the network.
export const OfflineScorecard = ({ matchId = "demo" }) => {
  const snap = loadScorecard(matchId);
  if (!snap) return (
    <div data-testid="offline-scorecard-empty" className="px-5 lg:px-8 pb-8">
      <OfflineBanner />
      <p className="mt-3 text-sm text-slate-400">No scorecard saved yet. Open the match once while online to read it offline.</p>
    </div>
  );
  const latest = snap.balls[snap.balls.length - 1];
  return (
    <div data-testid="offline-scorecard" className="px-5 lg:px-8 pb-8 grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:items-start">
      <div className="flex flex-col gap-4">
        <h2 className="font-display text-2xl font-extrabold uppercase leading-none">{snap.match.title}</h2>
        <OfflineBanner savedAt={snap.savedAt} />
        <Scoreboard match={snap.match} ball={latest} />
      </div>
      <BallFeed balls={snap.balls} />
    </div>
  );
};
