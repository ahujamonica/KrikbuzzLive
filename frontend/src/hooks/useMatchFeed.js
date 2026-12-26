import { useCallback, useEffect, useRef, useState } from "react";
import { api, errorText } from "@/lib/api";

const WS_BASE = process.env.REACT_APP_BACKEND_URL.replace(/^http/, "ws");
const KEEP = 60;

// Loads the match, backfills recent balls, then streams live over WebSocket, resuming from the last seq.
export const useMatchFeed = (matchId) => {
  const [match, setMatch] = useState(null);
  const [balls, setBalls] = useState([]);
  const [status, setStatus] = useState("loading");
  const [error, setError] = useState(null);
  const [attemptKey, setAttemptKey] = useState(0);
  const [chat, setChat] = useState([]);
  const [leaderboardTick, setLeaderboardTick] = useState(0);
  const lastSeq = useRef(0);

  const onEvent = useCallback((m) => {
    if (m.type === "commentary") {
      setBalls((prev) => prev.map((b) => (b.seq === m.ball_seq ? { ...b, commentary: m.text, commentary_source: m.source } : b)));
    } else if (m.type === "chat") {
      setChat((prev) => (prev.some((c) => c.id === m.id) ? prev : [...prev.slice(-99), m]));
    } else if (m.type === "leaderboard") {
      setLeaderboardTick((n) => n + 1);
    }
  }, []);

  const addBall = useCallback((b) => {
    if (b.seq <= lastSeq.current) return;
    lastSeq.current = b.seq;
    setBalls((prev) => [...prev.slice(-(KEEP - 1)), b]);
  }, []);

  useEffect(() => {
    let ws, timer, closed = false, attempt = 0;
    const connect = () => {
      ws = new WebSocket(`${WS_BASE}/api/ws?matchId=${matchId}&since=${lastSeq.current}&events=all`);
      ws.onopen = () => { attempt = 0; setStatus("live"); };
      ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.type === "ball") addBall(m); else onEvent(m); };
      ws.onclose = () => {
        if (closed) return;
        setStatus("reconnecting");
        timer = setTimeout(connect, Math.min(1000 * 2 ** attempt++, 10000));
      };
    };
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
        if (!closed) connect();
      } catch (e) {
        setError(errorText(e)); setStatus("error");
      }
    })();
    return () => { closed = true; clearTimeout(timer); ws?.close(); };
  }, [matchId, addBall, onEvent, attemptKey]);

  useEffect(() => {
    const id = setInterval(() => api.get(`/matches/${matchId}`).then((r) => setMatch(r.data)).catch(() => {}), 10000);
    return () => clearInterval(id);
  }, [matchId]);

  const retry = () => setAttemptKey((k) => k + 1);
  return { match, setMatch, balls, status, error, retry, chat, setChat, leaderboardTick };
};
