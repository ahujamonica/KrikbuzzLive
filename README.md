# Krikbuzz Live

Live T20 match centre: a demo match simulated ball by ball, a WebSocket live feed, over predictions with a leaderboard, moderated fan chat, AI commentary and "Ask the match".

## Setup

Stack: React (CRA + craco) · FastAPI · MongoDB. Services run under supervisor (backend `0.0.0.0:8001`, frontend `:3000`). Every API route is under `/api`.

Set these in `backend/.env` (never commit real values):

| Variable | Purpose |
|---|---|
| `MONGO_URL`, `DB_NAME` | MongoDB connection |
| `CORS_ORIGINS` | allowed origins |
| `JWT_SECRET`, `JWT_EXPIRE_DAYS` | auth tokens (7 days) |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME` | admin seeded at startup |
| `LLM_API_KEY` | your own Gemini key (Google AI Studio) |
| `LLM_PROVIDER`, `LLM_MODEL` | `gemini`, `gemini-3.5-flash-lite` (or `groq` + a Groq model) |
| `LLM_RPM`, `LLM_RPD` | per-minute / per-day AI call caps (12 / 900) |

Frontend: `REACT_APP_BACKEND_URL`. Preview only: `WDS_SOCKET_PATH=/wds-hmr` and `BACKEND_INTERNAL_URL` let the dev server proxy `/ws` to the backend.

Tests: `cd backend && python -m pytest tests -q` (they call the public preview URL).

## Architecture

- `cricket.py`: a pure T20 engine (wides, no-balls, wickets, strike rotation, two innings, chase, result, loops to the next game).
- `simulator.py`: one ball every 2 s. A Mongo lease guarantees a single simulator. `seq = last + 1` with a unique `(match_id, seq)` index, so seq never resets or duplicates, even across restarts.
- `hub.py` + `matches.py`: in-process fan-out. `/ws` (and `/api/ws`) `?matchId=&since=` subscribes first, replays balls after `since` from the DB, then streams live. A gap triggers a re-sync from the DB, so there are no gaps or duplicates. By default it sends only `{"type":"ball"}` messages; `&events=all` adds chat, commentary and leaderboard events.
- `predictions.py`: the over open for prediction is the next over without a delivery, so it stays open during the current over. A pick is locked under the simulator lock. Each user gets one pick per over per game. Picks score 10 (exact) or 3 (adjacent) once, and are voided if the innings ends first. Settlement also runs at startup.
- `chat.py` + `moderation.py`: 5 messages per 10 s per user (429). A word list (English, Hindi, Hinglish) runs first, then AI moderation (422).
- `commentary.py`: every ball gets a template line within about 1 s. While at least one viewer is connected, one AI call every 15 s replaces the templates of recent balls.
- `ask.py` + `stats.py`: code computes numbered facts from stored balls. The AI only rewords them. A number guard and a rule-based fallback mean no invented numbers. Questions the data can't answer are refused.
- Frontend: `useMatchFeed` (REST backfill + WebSocket with resume from last seq, commentary safety re-read, "Test reconnect"), with components under `components/match/`.

## AI usage

- The app uses the user's own Gemini key over its OpenAI-compatible endpoint. No Emergent credits are used.
- At most one call is in flight, the day resets at Pacific midnight, and usage is stored in `llm_usage`. Admins can see it at `GET /api/admin/llm-usage`.
- Commentary may use at most 60% of `LLM_RPD` and always leaves per-minute headroom for chat and Ask. When a cap is hit or the provider errors, the template line stays.
- Failed calls are counted separately from the daily cap, but still use per-minute slots.

## Known limits

- One backend process: the hub, the chat/ask limiters and the prediction lock live in memory. More instances would need Redis pub/sub and a DB lock.
- AI commentary covers only recent balls (last 30 s) and only while someone is watching; older balls keep their template line.
- The free-tier Gemini quota is set by Google. Under load or provider errors (503/429), moderation falls back to the word list only and Ask falls back to rules.
- Failed-login lockout: 5 failures per email + IP in 15 minutes. While locked, that email gets 429 from that IP, even with the right password.
- `/ws` on the published domain depends on the platform routing it to the backend; `/api/ws` always works.

## Live app
https://krikbuzz-auth.emergent.host
WebSocket: /api/ws (hosting does not route /ws).
Load test on this link: 50 clients, 0 missed balls.

## How I built it
I tested the features, found commentary missing on some balls and had it fixed. A code review found a prediction scoring bug, which was fixed with a test.
