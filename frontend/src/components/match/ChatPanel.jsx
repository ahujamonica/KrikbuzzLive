import { useEffect, useRef, useState } from "react";
import { Send } from "lucide-react";
import { api, errorText } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PLAY } from "@/constants/testIds";

const Message = ({ m, mine }) => (
  <li data-testid={PLAY.chatMessage} className={`flex flex-col ${mine ? "items-end" : "items-start"}`}>
    <span className="font-mono text-[10px] text-slate-500">{m.name}{m.role === "admin" ? " · admin" : ""}</span>
    <span className={`mt-0.5 max-w-[85%] rounded-2xl px-3 py-1.5 text-sm break-words ${mine ? "bg-[#FF8F1C] text-black" : "bg-[#1A2232]"}`}>{m.text}</span>
  </li>
);

export const ChatPanel = ({ matchId, messages, setMessages }) => {
  const { user } = useAuth();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const listRef = useRef(null);
  useEffect(() => { listRef.current?.scrollTo({ top: listRef.current.scrollHeight }); }, [messages]);

  const send = async (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    setBusy(true); setError(null);
    try {
      const { data } = await api.post(`/matches/${matchId}/chat`, { text });
      setMessages((prev) => (prev.some((c) => c.id === data.id) ? prev : [...prev, data]));
      setText("");
    } catch (err) { setError(errorText(err)); } finally { setBusy(false); }
  };

  return (
    <section data-testid={PLAY.chatPanel} aria-label="Fan chat" className="rounded-2xl border border-[#1F2B3E] bg-[#0B0E14]/60 p-4">
      <ol ref={listRef} data-testid={PLAY.chatList} aria-live="polite" className="h-72 overflow-y-auto flex flex-col gap-2 pr-1">
        {messages.length === 0 && <li className="text-sm text-slate-400 m-auto">No messages yet. Say hello!</li>}
        {messages.map((m) => <Message key={m.id} m={m} mine={m.user_id === user.id} />)}
      </ol>
      <form onSubmit={send} className="mt-3 flex gap-2">
        <label htmlFor="chat-input" className="sr-only">Message</label>
        <input id="chat-input" data-testid={PLAY.chatInput} value={text} maxLength={280} onChange={(e) => setText(e.target.value)}
          placeholder="Cheer your team…" className="kb-input flex-1 rounded-xl border px-3 py-2 text-sm" />
        <button data-testid={PLAY.chatSend} disabled={busy || !text.trim()} aria-label="Send message"
          className="rounded-xl bg-[#FF8F1C] px-3 text-black hover:bg-[#FFA143] disabled:opacity-50 transition-colors duration-150 active:scale-[0.98]">
          <Send className="h-4 w-4" aria-hidden="true" />
        </button>
      </form>
      {error && <p data-testid={PLAY.chatError} role="alert" className="mt-2 text-xs text-red-400">{error}</p>}
      <p className="mt-2 font-mono text-[10px] text-slate-500">Max 5 messages per 10 seconds · abusive messages are blocked</p>
    </section>
  );
};
