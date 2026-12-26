import { Loader2, WifiOff } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useMatchFeed } from "@/hooks/useMatchFeed";
import { MATCH } from "@/constants/testIds";
import { Scoreboard } from "./Scoreboard";
import { ThisOver } from "./ThisOver";
import { BallFeed } from "./BallFeed";
import { AdminSimControls } from "./AdminSimControls";
import { PredictPanel } from "./PredictPanel";
import { Leaderboard } from "./Leaderboard";
import { ChatPanel } from "./ChatPanel";
import { AskPanel } from "./AskPanel";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { PLAY } from "@/constants/testIds";

const TABS = [["feed", "Live", PLAY.tabFeed], ["predict", "Predict", PLAY.tabPredict], ["chat", "Chat", PLAY.tabChat],
  ["ask", "Ask", PLAY.tabAsk], ["leaders", "Leaders", PLAY.tabLeaders]];

const MatchTabs = ({ matchId, balls, latest, chat, setChat, tick }) => (
  <Tabs defaultValue="feed" data-testid={PLAY.tabs}>
    <TabsList className="grid grid-cols-5 w-full h-10 bg-[#0B0E14] border border-[#1F2B3E] rounded-xl p-1">
      {TABS.map(([v, label, id]) => (
        <TabsTrigger key={v} value={v} data-testid={id}
          className="rounded-lg text-[11px] font-bold uppercase tracking-wider text-slate-400 data-[state=active]:bg-[#FF8F1C] data-[state=active]:text-black">{label}</TabsTrigger>
      ))}
    </TabsList>
    <TabsContent value="feed" className="mt-4"><BallFeed balls={balls} /></TabsContent>
    <TabsContent value="predict" className="mt-4 flex flex-col gap-4">
      <PredictPanel matchId={matchId} latest={latest} onScored={tick} />
      <Leaderboard matchId={matchId} tick={tick} />
    </TabsContent>
    <TabsContent value="chat" className="mt-4"><ChatPanel matchId={matchId} messages={chat} setMessages={setChat} /></TabsContent>
    <TabsContent value="ask" className="mt-4"><AskPanel matchId={matchId} /></TabsContent>
    <TabsContent value="leaders" className="mt-4"><Leaderboard matchId={matchId} tick={tick} /></TabsContent>
  </Tabs>
);

const STATUS = {
  live: ["Live", "bg-red-500 kb-pulse"], loading: ["Connecting", "bg-slate-500"],
  reconnecting: ["Reconnecting", "bg-amber-400 kb-pulse"], error: ["Offline", "bg-slate-600"],
};

const ConnectionStatus = ({ status, paused, seq }) => {
  const [label, dot] = paused ? ["Paused", "bg-amber-400"] : STATUS[status];
  return (
    <div className="flex items-center gap-3">
      <span data-testid={paused ? MATCH.pausedBadge : MATCH.connectionStatus} role="status"
        className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-[#1A2232] border border-[#1F2B3E]">
        <span className={`h-1.5 w-1.5 rounded-full ${dot}`} aria-hidden="true" /> {label}
      </span>
      <span data-testid={MATCH.lastSeq} className="font-mono text-[10px] text-slate-500">#{seq}</span>
    </div>
  );
};

const ErrorState = ({ error, retry }) => (
  <div data-testid={MATCH.error} role="alert" className="rounded-2xl border border-red-500/40 bg-red-500/10 p-5 text-sm">
    <WifiOff className="h-5 w-5 text-red-400 mb-2" aria-hidden="true" />
    <p>Couldn't load the match: {error}</p>
    <button data-testid={MATCH.retryButton} onClick={retry} className="mt-3 text-xs font-bold uppercase tracking-wider text-[#FF8F1C] hover:underline">Try again</button>
  </div>
);

export const MatchCentre = ({ matchId = "demo" }) => {
  const { user } = useAuth();
  const { match, setMatch, balls, status, error, retry, chat, setChat, leaderboardTick } = useMatchFeed(matchId);
  const latest = balls[balls.length - 1];
  if (error) return <div className="px-5"><ErrorState error={error} retry={retry} /></div>;
  if (!match || !latest) return (
    <div data-testid={MATCH.loading} role="status" className="px-5 py-10 flex items-center justify-center gap-2 text-sm text-slate-400">
      <Loader2 className="h-5 w-5 animate-spin text-[#FF8F1C]" aria-hidden="true" /> Loading live match…
    </div>
  );
  return (
    <div data-testid={MATCH.centre} className="px-5 pb-6 flex flex-col gap-5 kb-rise">
      <div className="flex items-center justify-between">
        <h2 data-testid={MATCH.title} className="font-display text-2xl font-extrabold uppercase leading-none">{match.title}</h2>
        <ConnectionStatus status={status} paused={match.paused} seq={latest.seq} />
      </div>
      <Scoreboard match={match} ball={latest} />
      <ThisOver balls={balls} latest={latest} />
      {user.role === "admin" && <AdminSimControls match={match} onMatch={setMatch} />}
      <MatchTabs matchId={matchId} balls={balls} latest={latest} chat={chat} setChat={setChat} tick={leaderboardTick} />
    </div>
  );
};
