import { useCallback, useEffect, useRef, useState } from "react";
import { api, errorText } from "@/lib/api";
import { saveScorecard } from "@/lib/scorecardCache";

const WS_BASE = process.env.REACT_APP_BACKEND_URL.replace(/^http/, "ws");
const KEEP = 60;
const TEST_OFFLINE_MS = 10000;
const REPLAY_WINDOW_MS = 800; // the server replays missed balls in one burst right after reconnect

const summarize = (before, recovered) => {
  const seqs = recovered.map((b) => b.seq);
  return {
    fromSeq: before + 1, toSeq: seqs.length ? seqs[seqs.length - 1] : before, balls: recovered.length,
    runs: recovered.reduce((n, b) => n + b.runs, 0), wickets: recovered.filter((b) => b.wicket).length,
    gapless: seqs.every((s, i) => s === before + 1 + i),
  };
};

// Loads the match, backfills recent balls, then streams live over WebSocket, resuming from the last seq.
export const useMatchFeed = (matchId) => {
  const [match, setMatch] = useState(null);
  const [balls, setBalls] = useState([]);
  const [status, setStatus] = useState("loading");
  const [error, setError] = useState(null);
  const [attemptKey, setAttemptKey] = useState(0);
  const [chat, setChat] = useState([]);
  const [leaderboardTick, setLeaderboardTick] = useState(0);
  const [reconnectTest, setReconnectTest] = useState(null); // {phase, secondsLeft, summary}
  const [summary, setSummary] = useState(null);
  const lastSeq = useRef(0);
  const ballsRef = useRef([]);
  const testRef = useRef(null);
  const wsRef = useRef(null);
  const connectRef = useRef(() => {});

  const patchCommentary = useCallback((seq, text, source) => {
    setBalls((prev) => prev.map((b) => (b.seq === seq ? { ...b, commentary: text, commentary_source: source } : b)));
  }, []);

  const onEvent = useCallback((m) => {
    if (m.type === "commentary") patchCommentary(m.ball_seq, m.text, m.source);
    else if (m.type === "chat") setChat((prev) => (prev.some((c) => c.id === m.id) ? prev : [...prev.slice(-99), m]));
    else if (m.type === "leaderboard") setLeaderboardTick((n) => n + 1);
    else if (m.type === "innings_summary") setSummary(m);
  }, [patchCommentary]);

  const addBall = useCallback((b) => {
    if (b.seq <= lastSeq.current) return;
    lastSeq.current = b.seq;
    if (testRef.current?.recovering) testRef.current.recovered.push(b);
    setBalls((prev) => [...prev.slice(-(KEEP - 1)), { ...b, receivedAt: Date.now() }]);
  }, []);

  useEffect(() => { ballsRef.current = balls; }, [balls]);
  useEffect(() => { if (status === "live") saveScorecard(matchId, match, balls); }, [matchId, match, balls, status]);

  useEffect(() => {
    let timer, closed = false, attempt = 0;
    const connect = () => {
      const ws = new WebSocket(`${WS_BASE}/api/ws?matchId=${matchId}&since=${lastSeq.current}&events=all`);
      wsRef.current = ws;
      ws.onopen = () => {
        attempt = 0; setStatus("live");
        const t = testRef.current;
        if (t?.recovering) {
          setTimeout(() => {
            setReconnectTest({ phase: "done", summary: summarize(t.before, t.recovered) });
            testRef.current = null;
          }, REPLAY_WINDOW_MS);
        }
      };
      ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.type === "ball") addBall(m); else onEvent(m); };
      ws.onclose = () => {
        if (closed || wsRef.current !== ws) return;
        if (testRef.current && !testRef.current.recovering) { setStatus("offline"); return; }
        setStatus("reconnecting");
        timer = setTimeout(connect, Math.min(1000 * 2 ** attempt++, 10000));
      };
    };
    connectRef.current = connect;
    (async () => {
      try {
        setStatus("loading"); setError(null);
        const { data } = await api.get(`/matches/${matchId}`);
        setMatch(data);
        const since = lastSeq.current || Math.max(data.latest_seq - 36, 0);
        const r = await api.get(`/matches/${matchId}/balls`, { params: { since } });
        r.data.balls.forEach(addBall);
        const c = await api.get(`/matches/${matchId}/chat`);
        setChat(c.data.messages);
        api.get(`/matches/${matchId}/summaries`, { params: { limit: 1 } }).then((s) => setSummary(s.data.summaries[0] ?? null)).catch(() => {});
        if (!closed) connect();
      } catch (e) {
        setError(errorText(e)); setStatus("error");
      }
    })();
    return () => {
      closed = true; clearTimeout(timer); clearInterval(testRef.current?.tick); testRef.current = null;
      wsRef.current?.close(); wsRef.current = null;
    };
  }, [matchId, addBall, onEvent, attemptKey]);

  // Safety net: any ball still without commentary a few seconds after arrival is re-read from the API.
  useEffect(() => {
    const id = setInterval(async () => {
      const waiting = ballsRef.current.filter((b) => !b.commentary && Date.now() - b.receivedAt > 2500);
      if (!waiting.length) return;
      try {
        const since = waiting[0].seq - 1;
        const { data } = await api.get(`/matches/${matchId}/balls`, { params: { since, limit: KEEP } });
        data.balls.filter((b) => b.commentary).forEach((b) => patchCommentary(b.seq, b.commentary, b.commentary_source));
      } catch { /* next tick retries */ }
    }, 3000);
    return () => clearInterval(id);
  }, [matchId, patchCommentary]);

  useEffect(() => {
    const id = setInterval(() => api.get(`/matches/${matchId}`).then((r) => setMatch(r.data)).catch(() => {}), 10000);
    return () => clearInterval(id);
  }, [matchId]);

  const testReconnect = useCallback(() => {
    if (testRef.current || !wsRef.current) return;
    testRef.current = { before: lastSeq.current, recovered: [], recovering: false };
    wsRef.current.close();
    const startedAt = Date.now();
    setReconnectTest({ phase: "offline", secondsLeft: TEST_OFFLINE_MS / 1000 });
    const tick = setInterval(() => {
      const left = Math.max(0, Math.ceil((TEST_OFFLINE_MS - (Date.now() - startedAt)) / 1000));
      setReconnectTest((s) => (s?.phase === "offline" ? { ...s, secondsLeft: left } : s));
      if (left === 0) {
        clearInterval(tick);
        testRef.current.recovering = true;
        setReconnectTest({ phase: "recovering" });
        connectRef.current();
      }
    }, 250);
    testRef.current.tick = tick;
  }, []);

  const retry = () => setAttemptKey((k) => k + 1);
  return { match, setMatch, balls, status, error, retry, chat, setChat, leaderboardTick, reconnectTest, testReconnect, summary };
};
